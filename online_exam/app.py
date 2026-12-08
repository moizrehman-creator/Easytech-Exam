"""Flask application — Online MCQ Examination System with Proctoring."""
import io
import json
import os
import re
from datetime import datetime
from functools import wraps

from dotenv import load_dotenv
from flask import (
    Flask, render_template, request, redirect, url_for, session,
    flash, jsonify, send_file, abort,
)
from flask_wtf.csrf import CSRFProtect
from werkzeug.utils import secure_filename

from models import (
    db, Admin, Examination, Subject, Question, Option,
    Student, ExamAttempt, StudentAnswer,
    ProctoringEvent, ProctoringEvidence, ExamMonitoringSession, ProctoringReview,
)
from exam import (
    extract_paper, save_paper_to_exam, compute_results,
    build_results_workbook, ExtractionError,
    build_attempt_question_order, get_attempt_question_order,
    get_options_in_attempt_order,
)

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)

EVIDENCE_DIR = os.path.join(INSTANCE_DIR, "proctoring_evidence")
os.makedirs(EVIDENCE_DIR, exist_ok=True)

app = Flask(__name__, instance_path=INSTANCE_DIR)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-change-me"),
    SQLALCHEMY_DATABASE_URI=f"sqlite:///{os.path.join(INSTANCE_DIR, 'exam.db')}",
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    MAX_CONTENT_LENGTH=int(os.environ.get("MAX_CONTENT_LENGTH_MB", "10")) * 1024 * 1024,
    WTF_CSRF_TIME_LIMIT=None,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

csrf = CSRFProtect(app)
db.init_app(app)


# ---------------- Helpers ----------------

def _normalize(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("admin_id"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return wrapper


def _validate_paper_for_publish(exam: Examination) -> list[str]:
    errors = []
    if not exam.title or not exam.title.strip():
        errors.append("Test title is required.")
    if not exam.code or not re.match(r"^[A-Za-z0-9_-]{3,32}$", exam.code):
        errors.append("Test code must be 3-32 alphanumeric characters.")
    if not exam.subjects:
        errors.append("No subjects/questions loaded.")
    for s in exam.subjects:
        if not s.questions:
            errors.append(f"Subject '{s.name}' has no questions.")
        for q in s.questions:
            if len(q.options) != 4:
                errors.append(f"Question in '{s.name}' must have 4 options.")
            correct = [o for o in q.options if o.is_correct]
            if len(correct) != 1:
                errors.append(f"Question in '{s.name}' must have 1 correct option.")
    if exam.question_timer_enabled and (not exam.seconds_per_question or exam.seconds_per_question < 5):
        errors.append("Seconds per question must be ≥ 5.")
    return errors


def _current_attempt() -> ExamAttempt | None:
    aid = session.get("attempt_id")
    if not aid:
        return None
    return ExamAttempt.query.get(aid)


def _submit_attempt(attempt: ExamAttempt, commit: bool = True) -> None:
    if attempt.is_submitted:
        return
    attempt.is_submitted = True
    attempt.submitted_at = datetime.utcnow()
    if commit:
        db.session.commit()


def _student_attempt_or_403():
    attempt = _current_attempt()
    if not attempt:
        abort(403)
    return attempt


# ---------------- Bootstrap ----------------

@app.before_request
def _ensure_admin():
    if Admin.query.count() == 0:
        uname = os.environ.get("ADMIN_USERNAME", "admin")
        pwd = os.environ.get("ADMIN_PASSWORD", "admin123")
        a = Admin(username=uname)
        a.set_password(pwd)
        db.session.add(a)
        db.session.commit()


# ---------------- Auth ----------------

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        admin = Admin.query.filter_by(username=username).first()
        if admin and admin.check_password(password):
            session["admin_id"] = admin.id
            return redirect(url_for("admin_dashboard"))
        flash("Invalid credentials.", "error")
    return render_template("admin.html", page="login")


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin_id", None)
    return redirect(url_for("admin_login"))


# ---------------- Admin Dashboard ----------------

@app.route("/admin")
@admin_required
def admin_dashboard():
    exams = Examination.query.order_by(Examination.created_at.desc()).all()
    total_exams = len(exams)
    total_students = Student.query.count()
    published = Examination.query.filter_by(status="published").count()
    recent_attempts = (
        ExamAttempt.query.filter_by(is_submitted=True)
        .order_by(ExamAttempt.submitted_at.desc()).limit(8).all()
    )
    return render_template(
        "admin.html", page="dashboard",
        exams=exams, total_exams=total_exams,
        total_students=total_students,
        published_count=published,
        recent_attempts=recent_attempts,
    )


@app.route("/admin/exam/new", methods=["POST"])
@admin_required
def admin_new_exam():
    title = request.form.get("title", "Untitled Test").strip()[:200]
    code = request.form.get("code", "").strip() or f"EX{int(datetime.utcnow().timestamp())}"
    if not re.match(r"^[A-Za-z0-9_-]{3,32}$", code):
        flash("Code must be 3-32 alphanumeric.", "error")
        return redirect(url_for("admin_dashboard"))
    if Examination.query.filter_by(code=code).first():
        flash("Code already in use.", "error")
        return redirect(url_for("admin_dashboard"))
    exam = Examination(title=title, code=code, status="draft")
    db.session.add(exam)
    db.session.commit()
    return redirect(url_for("admin_paper", exam_id=exam.id))


@app.route("/admin/exam/<int:exam_id>/delete", methods=["POST"])
@admin_required
def admin_delete_exam(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    if exam.attempts:
        flash("Cannot delete exam with attempts.", "error")
        return redirect(url_for("admin_dashboard"))
    db.session.delete(exam)
    db.session.commit()
    flash("Exam deleted.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/exam/<int:exam_id>/duplicate", methods=["POST"])
@admin_required
def admin_duplicate_exam(exam_id):
    src = Examination.query.get_or_404(exam_id)
    base = f"{src.code}_copy"
    code = base[:32]
    n = 1
    while Examination.query.filter_by(code=code).first():
        n += 1
        suffix = f"_{n}"
        code = base[:32 - len(suffix)] + suffix
    new_exam = Examination(
        title=(src.title + " (Copy)")[:200],
        description=src.description, code=code,
        start_at=src.start_at, end_at=src.end_at,
        duration_min=src.duration_min,
        question_timer_enabled=src.question_timer_enabled,
        seconds_per_question=src.seconds_per_question,
        status="draft",
        randomize_questions=src.randomize_questions,
        randomize_options=src.randomize_options,
        questions_per_student=src.questions_per_student,
        violation_threshold=src.violation_threshold,
        auto_submit_on_violation=src.auto_submit_on_violation,
        require_fullscreen=src.require_fullscreen,
    )
    db.session.add(new_exam)
    db.session.flush()
    for s in src.subjects:
        new_subj = Subject(
            exam_id=new_exam.id, name=s.name,
            order_index=s.order_index,
            marks_per_question=s.marks_per_question,
        )
        db.session.add(new_subj)
        db.session.flush()
        for q in s.questions:
            new_q = Question(subject_id=new_subj.id, text=q.text, order_index=q.order_index)
            db.session.add(new_q)
            db.session.flush()
            for o in q.options:
                db.session.add(Option(
                    question_id=new_q.id, text=o.text,
                    is_correct=o.is_correct, order_index=o.order_index,
                ))
    db.session.commit()
    flash(f"Duplicated as '{new_exam.title}'.", "success")
    return redirect(url_for("admin_settings", exam_id=new_exam.id))


# ---------------- Question CRUD ----------------

@app.route("/admin/exam/<int:exam_id>/subject/<int:subject_id>/question/add", methods=["POST"])
@admin_required
def admin_question_add(exam_id, subject_id):
    exam = Examination.query.get_or_404(exam_id)
    if exam.is_frozen:
        abort(403)
    subj = Subject.query.filter_by(id=subject_id, exam_id=exam.id).first_or_404()
    text = request.form.get("text", "").strip()
    opts = [request.form.get(f"opt_{i}", "").strip() for i in "ABCD"]
    correct = request.form.get("correct", "").strip().upper()
    if not text or not all(opts) or correct not in ("A", "B", "C", "D"):
        flash("Question text, 4 options, and 1 correct required.", "error")
        return redirect(url_for("admin_paper", exam_id=exam.id))
    q = Question(subject_id=subj.id, text=text, order_index=len(subj.questions))
    db.session.add(q)
    db.session.flush()
    for i, letter in enumerate("ABCD"):
        db.session.add(Option(
            question_id=q.id, text=opts[i],
            is_correct=(letter == correct), order_index=i,
        ))
    db.session.commit()
    flash("Question added.", "success")
    return redirect(url_for("admin_paper", exam_id=exam.id))


@app.route("/admin/question/<int:question_id>/edit", methods=["POST"])
@admin_required
def admin_question_edit(question_id):
    q = Question.query.get_or_404(question_id)
    exam = q.subject.exam
    if exam.is_frozen:
        abort(403)
    text = request.form.get("text", "").strip()
    correct_letter = request.form.get("correct", "").strip().upper()
    if not text or correct_letter not in ("A", "B", "C", "D"):
        flash("Question text and correct option required.", "error")
        return redirect(url_for("admin_paper", exam_id=exam.id))
    q.text = text
    opts_sorted = sorted(q.options, key=lambda o: o.order_index)
    for i, letter in enumerate("ABCD"):
        if i >= len(opts_sorted):
            break
        new_text = request.form.get(f"opt_{letter}", "").strip()
        if not new_text:
            flash("All 4 options required.", "error")
            return redirect(url_for("admin_paper", exam_id=exam.id))
        opts_sorted[i].text = new_text
        opts_sorted[i].is_correct = (letter == correct_letter)
    db.session.commit()
    flash("Question updated.", "success")
    return redirect(url_for("admin_paper", exam_id=exam.id))


@app.route("/admin/question/<int:question_id>/delete", methods=["POST"])
@admin_required
def admin_question_delete(question_id):
    q = Question.query.get_or_404(question_id)
    exam = q.subject.exam
    if exam.is_frozen:
        abort(403)
    db.session.delete(q)
    db.session.commit()
    flash("Question deleted.", "success")
    return redirect(url_for("admin_paper", exam_id=exam.id))


# ---------------- Force-submit / delete attempt ----------------

@app.route("/admin/attempt/<int:attempt_id>/force-submit", methods=["POST"])
@admin_required
def admin_force_submit(attempt_id):
    attempt = ExamAttempt.query.get_or_404(attempt_id)
    if attempt.is_submitted:
        flash("Already submitted.", "error")
    else:
        attempt.is_submitted = True
        attempt.submitted_at = datetime.utcnow()
        db.session.commit()
        flash("Force-submitted.", "success")
    return redirect(url_for("admin_results", exam_id=attempt.exam_id))


@app.route("/admin/attempt/<int:attempt_id>/delete", methods=["POST"])
@admin_required
def admin_delete_attempt(attempt_id):
    attempt = ExamAttempt.query.get_or_404(attempt_id)
    exam_id = attempt.exam_id
    student = attempt.student
    db.session.delete(attempt)
    db.session.flush()
    if student:
        db.session.delete(student)
    db.session.commit()
    flash("Attempt removed. Student can retake.", "success")
    return redirect(url_for("admin_results", exam_id=exam_id))


# ---------------- Paper ----------------

@app.route("/admin/exam/<int:exam_id>/paper", methods=["GET", "POST"])
@admin_required
def admin_paper(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    if exam.is_frozen:
        flash("Exam is frozen.", "error")
        return redirect(url_for("admin_settings", exam_id=exam.id))

    extraction = None
    if request.method == "POST":
        f = request.files.get("docx")
        if not f or not f.filename:
            flash("Choose a DOCX file.", "error")
        elif not f.filename.lower().endswith(".docx"):
            flash("Only .docx allowed.", "error")
        else:
            try:
                extraction = extract_paper(f.stream)
                if extraction["errors"]:
                    flash("Extraction issues — fix before publishing.", "warning")
                else:
                    save_paper_to_exam(extraction, exam)
                    flash("Paper parsed.", "success")
                    return redirect(url_for("admin_paper", exam_id=exam.id))
            except Exception as e:
                flash(f"Parse error: {e}", "error")

    return render_template("admin.html", page="paper", exam=exam, extraction=extraction)


@app.route("/admin/exam/<int:exam_id>/subject/<int:subject_id>/marks", methods=["POST"])
@admin_required
def admin_set_marks(exam_id, subject_id):
    exam = Examination.query.get_or_404(exam_id)
    if exam.is_frozen:
        abort(403)
    subj = Subject.query.filter_by(id=subject_id, exam_id=exam.id).first_or_404()
    try:
        marks = int(request.form.get("marks_per_question", "1"))
        if marks < 1 or marks > 100:
            raise ValueError
    except ValueError:
        flash("Marks 1-100.", "error")
        return redirect(url_for("admin_settings", exam_id=exam.id))
    subj.marks_per_question = marks
    db.session.commit()
    flash(f"Marks for {subj.name} updated.", "success")
    return redirect(url_for("admin_settings", exam_id=exam.id))


# ---------------- Settings / Publish ----------------

@app.route("/admin/exam/<int:exam_id>/settings", methods=["GET", "POST"])
@admin_required
def admin_settings(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    if exam.is_frozen and request.method == "POST":
        flash("Frozen — cannot modify.", "error")
        return redirect(url_for("admin_settings", exam_id=exam.id))

    if request.method == "POST":
        action = request.form.get("action", "settings")

        if action == "settings":
            new_code = request.form.get("code", exam.code).strip()
            if not re.match(r"^[A-Za-z0-9_-]{3,32}$", new_code):
                flash("Code must be 3-32 alphanumeric.", "error")
                return redirect(url_for("admin_settings", exam_id=exam.id))
            if new_code != exam.code and Examination.query.filter_by(code=new_code).first():
                flash("Code already in use.", "error")
                return redirect(url_for("admin_settings", exam_id=exam.id))
            exam.code = new_code
            exam.title = request.form.get("title", exam.title).strip()[:200]
            exam.description = request.form.get("description", "").strip()
            exam.question_timer_enabled = request.form.get("question_timer_enabled") == "on"
            try:
                exam.seconds_per_question = max(5, int(request.form.get("seconds_per_question", "60")))
            except ValueError:
                exam.seconds_per_question = 60

            start = request.form.get("start_at", "").strip()
            end = request.form.get("end_at", "").strip()
            try:
                exam.start_at = datetime.fromisoformat(start) if start else None
                exam.end_at = datetime.fromisoformat(end) if end else None
            except ValueError:
                flash("Invalid date format.", "error")
                return redirect(url_for("admin_settings", exam_id=exam.id))

            duration = request.form.get("duration_min", "").strip()
            exam.duration_min = int(duration) if duration.isdigit() else None

            # --- New randomization + proctoring controls ---
            exam.randomize_questions = request.form.get("randomize_questions") == "on"
            exam.randomize_options = request.form.get("randomize_options") == "on"
            qps = request.form.get("questions_per_student", "").strip()
            exam.questions_per_student = int(qps) if qps.isdigit() and int(qps) > 0 else None
            try:
                exam.violation_threshold = max(1, int(request.form.get("violation_threshold", "3")))
            except ValueError:
                exam.violation_threshold = 3
            exam.auto_submit_on_violation = request.form.get("auto_submit_on_violation") == "on"
            exam.require_fullscreen = request.form.get("require_fullscreen") == "on"

            db.session.commit()
            flash("Settings saved.", "success")

        elif action == "rename_subject":
            sid = request.form.get("subject_id", type=int)
            new_name = request.form.get("name", "").strip()[:120]
            if not new_name:
                flash("Name required.", "error")
                return redirect(url_for("admin_settings", exam_id=exam.id))
            subj = Subject.query.filter_by(id=sid, exam_id=exam.id).first_or_404()
            subj.name = new_name
            db.session.commit()
            flash("Subject renamed.", "success")

        elif action == "delete_subject":
            sid = request.form.get("subject_id", type=int)
            subj = Subject.query.filter_by(id=sid, exam_id=exam.id).first_or_404()
            db.session.delete(subj)
            db.session.commit()
            flash(f"Subject '{subj.name}' deleted.", "success")

        return redirect(url_for("admin_settings", exam_id=exam.id))

    return render_template("admin.html", page="settings", exam=exam)


@app.route("/admin/exam/<int:exam_id>/publish", methods=["POST"])
@admin_required
def admin_publish(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    errors = _validate_paper_for_publish(exam)
    if errors:
        for e in errors:
            flash(e, "error")
        return redirect(url_for("admin_settings", exam_id=exam.id))
    exam.status = "published"
    db.session.commit()
    flash("Published.", "success")
    return redirect(url_for("admin_settings", exam_id=exam.id))


@app.route("/admin/exam/<int:exam_id>/unpublish", methods=["POST"])
@admin_required
def admin_unpublish(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    exam.status = "inactive"
    db.session.commit()
    flash("Deactivated.", "success")
    return redirect(url_for("admin_settings", exam_id=exam.id))


# ---------------- Results ----------------

@app.route("/admin/exam/<int:exam_id>/results")
@admin_required
def admin_results(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    attempts = (
        ExamAttempt.query.filter_by(exam_id=exam.id)
        .join(Student).order_by(ExamAttempt.submitted_at.desc().nullslast()).all()
    )
    rows = [{"attempt": a, "result": compute_results(a) if a.is_submitted else None}
            for a in attempts]
    return render_template("admin.html", page="results", exam=exam, rows=rows)


@app.route("/admin/exam/<int:exam_id>/results.xlsx")
@admin_required
def admin_results_xlsx(exam_id):
    exam = Examination.query.get_or_404(exam_id)
    bio = build_results_workbook(exam)
    fname = f"results_{exam.code}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return send_file(
        bio,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True, download_name=fname,
    )


# ---------------- Proctoring (Admin) ----------------

@app.route("/admin/proctoring")
@admin_required
def admin_proctoring():
    exam_id = request.args.get("exam_id", type=int)
    severity = request.args.get("severity", "")
    status = request.args.get("status", "")

    q = ProctoringEvent.query
    if exam_id:
        q = q.filter_by(exam_id=exam_id)
    if severity:
        q = q.filter_by(severity=severity)
    if status:
        q = q.filter_by(review_status=status)
    events = q.order_by(ProctoringEvent.created_at.desc()).limit(300).all()

    active = ExamMonitoringSession.query.filter_by(is_active=True).count()
    total_events = ProctoringEvent.query.count()
    pending = ProctoringEvent.query.filter_by(review_status="pending").count()
    exams = Examination.query.order_by(Examination.created_at.desc()).all()

    return render_template(
        "admin.html", page="proctoring",
        events=events, active_students=active,
        total_events=total_events, pending_reviews=pending,
        exams=exams, selected_exam=exam_id,
        selected_severity=severity, selected_status=status,
    )


@app.route("/admin/proctoring/evidence/<int:event_id>")
@admin_required
def admin_proctoring_evidence(event_id):
    ev = ProctoringEvent.query.get_or_404(event_id)
    if not ev.evidence_ref:
        abort(404)
    path = os.path.join(EVIDENCE_DIR, ev.evidence_ref)
    if not os.path.exists(path):
        abort(404)
    return send_file(path, mimetype="image/jpeg")


@app.route("/admin/proctoring/event/<int:event_id>/review", methods=["POST"])
@admin_required
def admin_proctoring_review(event_id):
    ev = ProctoringEvent.query.get_or_404(event_id)
    action = request.form.get("action", "reviewed")
    if action not in ("reviewed", "dismissed", "flagged"):
        flash("Invalid action.", "error")
        return redirect(url_for("admin_proctoring"))
    ev.review_status = action
    ev.admin_note = request.form.get("note", "").strip()[:2000]
    db.session.add(ProctoringReview(
        event_id=ev.id, admin_id=session["admin_id"],
        action=action, note=ev.admin_note,
    ))
    db.session.commit()
    flash(f"Event marked {action}.", "success")
    return redirect(request.referrer or url_for("admin_proctoring"))


@app.route("/admin/proctoring/export")
@admin_required
def admin_proctoring_export():
    import csv
    exam_id = request.args.get("exam_id", type=int)
    q = ProctoringEvent.query
    if exam_id:
        q = q.filter_by(exam_id=exam_id)
    events = q.order_by(ProctoringEvent.created_at.desc()).all()

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Event ID", "Student", "Exam", "Event Type", "Severity",
                "Duration(s)", "Status", "Note", "Created At"])
    for e in events:
        w.writerow([e.id, e.student.name if e.student else "",
                    e.exam.title if e.exam else "", e.event_type, e.severity,
                    e.duration_seconds, e.review_status, e.admin_note,
                    e.created_at.strftime("%Y-%m-%d %H:%M:%S")])
    data = buf.getvalue().encode("utf-8")
    fname = f"proctoring_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    return send_file(io.BytesIO(data), mimetype="text/csv",
                     as_attachment=True, download_name=fname)


# ---------------- Student Flow ----------------

@app.route("/", methods=["GET"])
def student_home():
    return render_template("student.html", page="home")


@app.route("/student/start", methods=["POST"])
def student_start():
    name = request.form.get("name", "").strip()
    code = request.form.get("code", "").strip()
    if not name or not code:
        flash("Fill name and code.", "error")
        return redirect(url_for("student_home"))

    exam = Examination.query.filter_by(code=code).first()
    if not exam or not exam.is_available():
        flash("Exam not available.", "error")
        return redirect(url_for("student_home"))

    norm = _normalize(name)
    existing = Student.query.filter_by(normalized_name=norm, exam_id=exam.id).first()
    if existing:
        flash("You already attempted this exam.", "error")
        return redirect(url_for("student_home"))

    student = Student(name=name[:120], normalized_name=norm, exam_id=exam.id)
    db.session.add(student)
    db.session.flush()

    attempt = ExamAttempt(
        student_id=student.id, exam_id=exam.id,
        started_at=datetime.utcnow(),
        current_question_index=0,
        current_question_started_at=datetime.utcnow(),
        timer_started_at=None,          # <-- timer NOT started yet
    )
    db.session.add(attempt)
    db.session.flush()

    # Persist randomized order ONCE
    build_attempt_question_order(exam, attempt)

    
    # Create monitoring session only if one does not already exist
    monitoring_session = ExamMonitoringSession.query.filter_by(
        attempt_id=attempt.id
    ).first()

    if monitoring_session is None:
        monitoring_session = ExamMonitoringSession(
            attempt_id=attempt.id
        )
        db.session.add(monitoring_session)
    else:
        monitoring_session.is_active = True
        monitoring_session.last_heartbeat = datetime.utcnow()

    exam.is_frozen = True
    db.session.commit()


    session["attempt_id"] = attempt.id
    session["student_id"] = student.id
    return redirect(url_for("exam_instructions"))


@app.route("/exam/instructions")
def exam_instructions():
    attempt = _current_attempt()
    if not attempt:
        return redirect(url_for("student_home"))
    if attempt.is_submitted:
        return redirect(url_for("exam_complete"))

    exam = attempt.exam
    questions, _ = get_attempt_question_order(exam, attempt)
    total_q = len(questions)

    per_q = exam.seconds_per_question if exam.question_timer_enabled else None
    computed_total_seconds = (total_q * per_q) if per_q else None

    if exam.duration_min:
        overall_display = f"{exam.duration_min} minutes"
    elif computed_total_seconds:
        mins = computed_total_seconds // 60
        secs = computed_total_seconds % 60
        overall_display = f"~{mins} min {secs} sec (per-Q timer × {total_q} Q)"
    else:
        overall_display = "No overall limit"

    if exam.start_at and exam.end_at:
        window_display = (f"{exam.start_at.strftime('%d %b %Y, %I:%M %p')} → "
                          f"{exam.end_at.strftime('%d %b %Y, %I:%M %p')}")
    elif exam.start_at:
        window_display = f"Opens {exam.start_at.strftime('%d %b %Y, %I:%M %p')}"
    elif exam.end_at:
        window_display = f"Closes {exam.end_at.strftime('%d %b %Y, %I:%M %p')}"
    else:
        window_display = "Always available while published"

    return render_template(
        "exam.html", page="instructions",
        attempt=attempt, exam=exam, student=attempt.student,
        summary={
            "student_name": attempt.student.name,
            "exam_code": exam.code,
            "test_title": exam.title,
            "test_description": exam.description or "",
            "total_questions": total_q,
            "total_marks": exam.total_marks(),
            "subjects": [{"name": s.name, "count": len(s.questions),
                          "marks_per_q": s.marks_per_question} for s in exam.subjects],
            "per_question_seconds": per_q,
            "overall_display": overall_display,
            "window_display": window_display,
            "require_camera": True,
            "require_fullscreen": exam.require_fullscreen,
        },
    )


@app.route("/exam/begin", methods=["POST"])
def exam_begin():
    attempt = _current_attempt()
    if not attempt or attempt.is_submitted:
        return redirect(url_for("student_home"))

    # Start the timer only NOW — when the student actually clicks "Start".
    if attempt.timer_started_at is None:
        attempt.timer_started_at = datetime.utcnow()
        attempt.current_question_started_at = datetime.utcnow()
        db.session.commit()

    return redirect(url_for("exam_question"))

@app.route("/exam/question")
def exam_question():
    attempt = _current_attempt()
    if not attempt:
        return redirect(url_for("student_home"))
    if attempt.is_submitted:
        return redirect(url_for("exam_complete"))

    exam = attempt.exam
    questions, option_map = get_attempt_question_order(exam, attempt)
    idx = attempt.current_question_index

    if idx >= len(questions):
        _submit_attempt(attempt)
        return redirect(url_for("exam_complete"))

    q = questions[idx]
    ordered_opts = get_options_in_attempt_order(q, option_map)
    safe_opts = [{"id": o.id, "text": o.text} for o in ordered_opts]

    if exam.question_timer_enabled and attempt.timer_started_at is not None:
        elapsed = (datetime.utcnow() - attempt.current_question_started_at).total_seconds()
        remaining = max(0, int(exam.seconds_per_question - elapsed))
    else:
        remaining = None    # timer waiting / disabled

    total_q = len(questions)
    if exam.duration_min:
        overall_display = f"{exam.duration_min} min"
    elif exam.question_timer_enabled:
        overall_display = f"~{(total_q * exam.seconds_per_question) // 60} min"
    else:
        overall_display = "No limit"

    return render_template(
        "exam.html", page="question",
        attempt=attempt, exam=exam, student=attempt.student,
        question=q, subject=q.subject, options=safe_opts,
        q_number=idx + 1, q_total=total_q,
        remaining=remaining, seconds_per_question=exam.seconds_per_question,
        overall_display=overall_display,
    )


@app.route("/exam/answer", methods=["POST"])
def exam_answer():
    attempt = _current_attempt()
    if not attempt:
        return jsonify({"error": "No attempt", "redirect": url_for("student_home")}), 400
    if attempt.is_submitted:
        return jsonify({"redirect": url_for("exam_complete")})

    exam = attempt.exam
    questions, _ = get_attempt_question_order(exam, attempt)
    idx = attempt.current_question_index

    if idx >= len(questions):
        _submit_attempt(attempt)
        return jsonify({"redirect": url_for("exam_complete")})

    current_q = questions[idx]
    data = request.get_json(silent=True) or {}
    qid = data.get("question_id")
    opt_id = data.get("option_id")
    timed_out = bool(data.get("timeout"))

    if qid != current_q.id:
        return jsonify({"redirect": url_for("exam_question")})

    if exam.question_timer_enabled and attempt.timer_started_at is not None:
        elapsed = (datetime.utcnow() - attempt.current_question_started_at).total_seconds()
        if elapsed > exam.seconds_per_question + 3:
            timed_out = True
            opt_id = None

    if opt_id is not None and not timed_out:
        valid = Option.query.filter_by(id=opt_id, question_id=current_q.id).first()
        if not valid:
            return jsonify({"error": "Invalid option"}), 400

    existing = StudentAnswer.query.filter_by(
        attempt_id=attempt.id, question_id=current_q.id
    ).first()
    if existing:
        existing.option_id = opt_id if not timed_out else None
        existing.is_timeout = timed_out
        existing.answered_at = datetime.utcnow()
    else:
        db.session.add(StudentAnswer(
            attempt_id=attempt.id, question_id=current_q.id,
            option_id=opt_id if not timed_out else None,
            is_timeout=timed_out,
        ))

    attempt.current_question_index = idx + 1
    attempt.current_question_started_at = datetime.utcnow()

    if attempt.current_question_index >= len(questions):
        attempt.is_submitted = True
        attempt.submitted_at = datetime.utcnow()
        db.session.commit()
        return jsonify({"redirect": url_for("exam_complete")})

    db.session.commit()
    return jsonify({"redirect": url_for("exam_question")})


@app.route("/exam/complete")
def exam_complete():
    attempt = _current_attempt()
    if not attempt:
        return redirect(url_for("student_home"))
    if not attempt.is_submitted:
        _submit_attempt(attempt)
    return render_template(
        "exam.html", page="complete",
        attempt=attempt, exam=attempt.exam, student=attempt.student,
    )


# ---------------- Proctoring (Student side) ----------------

ALLOWED_EVENT_TYPES = {
    "tab_switch", "window_blur", "fullscreen_exit", "fullscreen_enter",
    "page_reload_attempt", "copy_attempt", "paste_attempt", "right_click",
    "face_missing", "multiple_faces", "camera_denied", "camera_interrupted",
    "head_movement", "exam_start",
}


@app.route("/exam/monitor/event", methods=["POST"])
def exam_monitor_event():
    attempt = _student_attempt_or_403()
    data = request.get_json(silent=True) or {}
    event_type = (data.get("event_type") or "").strip()[:48]
    if event_type not in ALLOWED_EVENT_TYPES:
        return jsonify({"error": "invalid event"}), 400

    severity = data.get("severity", "low")
    if severity not in ("low", "medium", "high"):
        severity = "low"

    duration = float(data.get("duration", 0) or 0)
    extra = data.get("extra")

    # For multiple_faces, store the detected count in duration + a readable note.
    auto_note = ""
    if event_type == "multiple_faces" and extra is not None:
        try:
            count = int(extra)
            duration = float(count)  # store face count
            auto_note = f"{count} faces detected in camera"
        except (TypeError, ValueError):
            pass

    ev = ProctoringEvent(
        attempt_id=attempt.id,
        exam_id=attempt.exam_id,
        student_id=attempt.student_id,
        event_type=event_type,
        severity=severity,
        duration_seconds=duration,
        admin_note=auto_note,
    )
    db.session.add(ev)
    db.session.commit()

    count = ProctoringEvent.query.filter_by(
        attempt_id=attempt.id, event_type=event_type
    ).count()

    ms = ExamMonitoringSession.query.filter_by(attempt_id=attempt.id).first()
    if ms:
        ms.last_heartbeat = datetime.utcnow()
        if event_type == "camera_denied":
            ms.camera_enabled = False
        db.session.commit()

    exam = attempt.exam
    if exam.auto_submit_on_violation and count >= exam.violation_threshold:
        _submit_attempt(attempt)
        return jsonify({"auto_submitted": True,
                        "redirect": url_for("exam_complete")})

    return jsonify({"ok": True, "violation_count": count, "event_id": ev.id})

@app.route("/exam/monitor/latest-event")
def exam_monitor_latest_event():
    attempt = _current_attempt()
    if not attempt:
        return jsonify({"event_id": None})
    ev = ProctoringEvent.query.filter_by(attempt_id=attempt.id)\
        .order_by(ProctoringEvent.id.desc()).first()
    return jsonify({"event_id": ev.id if ev else None})


@app.route("/exam/monitor/evidence/<int:event_id>", methods=["POST"])
def exam_monitor_evidence(event_id):
    attempt = _student_attempt_or_403()
    ev = ProctoringEvent.query.filter_by(id=event_id, attempt_id=attempt.id).first_or_404()

    file = request.files.get("snapshot")
    if not file:
        return jsonify({"error": "no file"}), 400
    raw = file.read()
    if len(raw) > 500 * 1024:
        return jsonify({"error": "too large"}), 400
    if not raw.startswith(b"\xff\xd8"):  # JPEG magic
        return jsonify({"error": "not jpeg"}), 400

    fname = secure_filename(
        f"{attempt.id}_{event_id}_{int(datetime.utcnow().timestamp())}.jpg"
    )
    with open(os.path.join(EVIDENCE_DIR, fname), "wb") as f:
        f.write(raw)

    ev.evidence_ref = fname
    db.session.add(ProctoringEvidence(
        event_id=ev.id, file_path=fname, mime_type="image/jpeg",
    ))
    db.session.commit()
    return jsonify({"ok": True})


@app.route("/exam/monitor/heartbeat", methods=["POST"])
def exam_monitor_heartbeat():
    attempt = _student_attempt_or_403()
    ms = ExamMonitoringSession.query.filter_by(attempt_id=attempt.id).first()
    if ms:
        ms.last_heartbeat = datetime.utcnow()
        db.session.commit()
    return jsonify({"ok": True})

# ==================== PROCTORING DELETE ROUTES ====================

@app.route("/admin/proctoring/event/<int:event_id>/delete", methods=["POST"])
@admin_required
def admin_proctoring_delete_one(event_id):
    ev = ProctoringEvent.query.get_or_404(event_id)
    # Delete evidence file
    if ev.evidence_ref:
        p = os.path.join(EVIDENCE_DIR, ev.evidence_ref)
        if os.path.exists(p):
            try:
                os.remove(p)
            except Exception:
                pass
    # Delete related reviews + evidence rows
    ProctoringReview.query.filter_by(event_id=ev.id).delete()
    ProctoringEvidence.query.filter_by(event_id=ev.id).delete()
    db.session.delete(ev)
    db.session.commit()
    flash("Event deleted.", "success")
    return redirect(request.referrer or url_for("admin_proctoring"))


@app.route("/admin/proctoring/clear", methods=["POST"])
@admin_required
def admin_proctoring_clear():
    """Clear all events for a specific exam, or all orphans, or everything."""
    scope = request.form.get("scope", "all")   # all | orphans | exam
    exam_id = request.form.get("exam_id", type=int)

    if scope == "exam" and exam_id:
        events = ProctoringEvent.query.filter_by(exam_id=exam_id).all()
    elif scope == "orphans":
        live_attempt_ids = {a.id for a in ExamAttempt.query.all()}
        live_student_ids = {s.id for s in Student.query.all()}
        live_exam_ids = {e.id for e in Examination.query.all()}
        events = [
            ev for ev in ProctoringEvent.query.all()
            if (ev.attempt_id not in live_attempt_ids
                or ev.student_id not in live_student_ids
                or ev.exam_id not in live_exam_ids)
        ]
    else:  # all
        events = ProctoringEvent.query.all()

    deleted = 0
    for ev in events:
        if ev.evidence_ref:
            p = os.path.join(EVIDENCE_DIR, ev.evidence_ref)
            if os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass
        ProctoringReview.query.filter_by(event_id=ev.id).delete()
        ProctoringEvidence.query.filter_by(event_id=ev.id).delete()
        db.session.delete(ev)
        deleted += 1

    db.session.commit()
    flash(f"Deleted {deleted} event(s).", "success")
    return redirect(url_for("admin_proctoring"))

# ---------------- App init ----------------

with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
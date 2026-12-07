"""Database models for the Online MCQ Examination System."""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class Admin(db.Model):
    __tablename__ = "admins"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    def set_password(self, pw: str) -> None:
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw: str) -> bool:
        return check_password_hash(self.password_hash, pw)


class Examination(db.Model):
    __tablename__ = "examinations"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    start_at = db.Column(db.DateTime, nullable=True)
    end_at = db.Column(db.DateTime, nullable=True)
    duration_min = db.Column(db.Integer, nullable=True)
    question_timer_enabled = db.Column(db.Boolean, default=True)
    seconds_per_question = db.Column(db.Integer, default=60)
    status = db.Column(db.String(16), default="draft")
    is_frozen = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # --- NEW: randomization + proctoring control ---
    randomize_questions = db.Column(db.Boolean, default=False)
    randomize_options = db.Column(db.Boolean, default=False)
    questions_per_student = db.Column(db.Integer, nullable=True)
    violation_threshold = db.Column(db.Integer, default=3)
    auto_submit_on_violation = db.Column(db.Boolean, default=False)
    require_fullscreen = db.Column(db.Boolean, default=True)

    subjects = db.relationship(
        "Subject", backref="exam", cascade="all, delete-orphan",
        order_by="Subject.order_index",
    )
    attempts = db.relationship(
        "ExamAttempt", backref="exam", cascade="all, delete-orphan"
    )

    def total_questions(self) -> int:
        return sum(len(s.questions) for s in self.subjects)

    def total_marks(self) -> int:
        return sum(len(s.questions) * s.marks_per_question for s in self.subjects)

    def is_available(self, now: datetime | None = None) -> bool:
        now = now or datetime.utcnow()
        if self.status != "published":
            return False
        if self.start_at and now < self.start_at:
            return False
        if self.end_at and now > self.end_at:
            return False
        return True


class Subject(db.Model):
    __tablename__ = "subjects"
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    order_index = db.Column(db.Integer, default=0)
    marks_per_question = db.Column(db.Integer, default=1)

    questions = db.relationship(
        "Question", backref="subject", cascade="all, delete-orphan",
        order_by="Question.order_index",
    )


class Question(db.Model):
    __tablename__ = "questions"
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"), nullable=False, index=True)
    text = db.Column(db.Text, nullable=False)
    order_index = db.Column(db.Integer, default=0)

    options = db.relationship(
        "Option", backref="question", cascade="all, delete-orphan",
        order_by="Option.order_index",
    )


class Option(db.Model):
    __tablename__ = "options"
    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False, index=True)
    text = db.Column(db.Text, nullable=False)
    is_correct = db.Column(db.Boolean, default=False, nullable=False)
    order_index = db.Column(db.Integer, default=0)


class Student(db.Model):
    __tablename__ = "students"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    normalized_name = db.Column(db.String(120), nullable=False, index=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("normalized_name", "exam_id", name="uq_student_per_exam"),
    )

    attempt = db.relationship(
        "ExamAttempt", backref="student", uselist=False, cascade="all, delete-orphan"
    )


class ExamAttempt(db.Model):
    __tablename__ = "exam_attempts"
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False, unique=True, index=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False, index=True)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    submitted_at = db.Column(db.DateTime, nullable=True)
    current_question_index = db.Column(db.Integer, default=0)
    current_question_started_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_submitted = db.Column(db.Boolean, default=False)

    # NEW
    timer_started_at = db.Column(db.DateTime, nullable=True)

    # existing randomization columns stay
    question_order_json = db.Column(db.Text, nullable=True)
    option_orders_json = db.Column(db.Text, nullable=True)

    answers = db.relationship(
        "StudentAnswer", backref="attempt", cascade="all, delete-orphan"
    )


class StudentAnswer(db.Model):
    __tablename__ = "student_answers"
    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("exam_attempts.id"), nullable=False, index=True)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.id"), nullable=False, index=True)
    option_id = db.Column(db.Integer, db.ForeignKey("options.id"), nullable=True)
    answered_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_timeout = db.Column(db.Boolean, default=False)

    question = db.relationship("Question")
    option = db.relationship("Option")

    __table_args__ = (
        db.UniqueConstraint("attempt_id", "question_id", name="uq_answer_per_question"),
    )


# ==================== PROCTORING MODELS (NEW) ====================

class ProctoringEvent(db.Model):
    __tablename__ = "proctoring_events"
    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("exam_attempts.id"), nullable=False, index=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False, index=True)
    event_type = db.Column(db.String(48), nullable=False, index=True)
    severity = db.Column(db.String(16), default="low")
    duration_seconds = db.Column(db.Float, default=0.0)
    violation_count = db.Column(db.Integer, default=1)
    evidence_ref = db.Column(db.String(255), nullable=True)
    review_status = db.Column(db.String(16), default="pending")
    admin_note = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    student = db.relationship("Student")
    exam = db.relationship("Examination")
    evidence = db.relationship("ProctoringEvidence", backref="event",
                               uselist=False, cascade="all, delete-orphan")


class ProctoringEvidence(db.Model):
    __tablename__ = "proctoring_evidence"
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey("proctoring_events.id"),
                         nullable=False, unique=True, index=True)
    file_path = db.Column(db.String(255), nullable=False)
    mime_type = db.Column(db.String(32), default="image/jpeg")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ExamMonitoringSession(db.Model):
    __tablename__ = "exam_monitoring_sessions"
    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("exam_attempts.id"),
                           nullable=False, unique=True, index=True)
    is_active = db.Column(db.Boolean, default=True)
    camera_enabled = db.Column(db.Boolean, default=False)
    fullscreen_active = db.Column(db.Boolean, default=False)
    last_heartbeat = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ProctoringReview(db.Model):
    __tablename__ = "proctoring_reviews"
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey("proctoring_events.id"),
                         nullable=False, index=True)
    admin_id = db.Column(db.Integer, db.ForeignKey("admins.id"), nullable=False)
    action = db.Column(db.String(32), nullable=False)
    note = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
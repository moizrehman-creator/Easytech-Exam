"""DOCX extraction, scoring, randomization, and Excel export logic."""
import json
import random
import re
from datetime import datetime
from io import BytesIO
from typing import Optional

from docx import Document
from docx.document import Document as DocxDocument
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from models import (
    db, Examination, Subject, Question, Option, Student,
    ExamAttempt, StudentAnswer,
)


# ---------------------- DOCX EXTRACTION ----------------------

SUBJECT_RE = re.compile(r"^\s*SUBJECT\s*[:\-]\s*(.+?)\s*$", re.IGNORECASE)
QUESTION_RE = re.compile(r"^\s*Q\s*\d+\s*[\.\)\:]\s*(.+)$", re.IGNORECASE)
OPTION_RE = re.compile(r"^\s*([A-Da-d])\s*[\)\.\:]\s*(.+)$")


class ExtractionError(Exception):
    pass


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _paragraph_has_bold_in_range(p, start_char: int, end_char: int) -> bool:
    pos = 0
    for run in p.runs:
        run_len = len(run.text)
        run_start, run_end = pos, pos + run_len
        if run_end > start_char and run_start < end_char:
            if run.bold:
                return True
        pos = run_end
    return False


def extract_paper(file_stream) -> dict:
    doc: DocxDocument = Document(file_stream)
    subjects: list[dict] = []
    errors: list[str] = []

    current_subject: Optional[dict] = None
    current_question: Optional[dict] = None
    q_number_in_subject = 0

    for para in doc.paragraphs:
        raw = "".join(r.text for r in para.runs)
        text = _clean(raw)
        if not text:
            continue

        m_subj = SUBJECT_RE.match(text)
        if m_subj:
            current_subject = {"name": m_subj.group(1).strip(), "questions": []}
            subjects.append(current_subject)
            current_question = None
            q_number_in_subject = 0
            continue

        m_q = QUESTION_RE.match(text)
        if m_q:
            if current_subject is None:
                errors.append(f"Question before any SUBJECT heading: '{text[:60]}'")
                continue
            q_number_in_subject += 1
            current_question = {
                "text": m_q.group(1).strip(),
                "options": [],
                "_qnum": q_number_in_subject,
            }
            current_subject["questions"].append(current_question)
            continue

        m_opt = OPTION_RE.match(text)
        if m_opt:
            if current_question is None:
                errors.append(f"Option without question: '{text[:60]}'")
                continue
            letter = m_opt.group(1).upper()
            opt_body_start = raw.find(m_opt.group(2)[:5]) if m_opt.group(2) else 0
            if opt_body_start < 0:
                opt_body_start = 0
            is_bold = _paragraph_has_bold_in_range(para, opt_body_start, len(raw))
            current_question["options"].append(
                {"letter": letter, "text": m_opt.group(2).strip(), "is_correct": is_bold}
            )
            continue

        if current_question is not None and not current_question["options"]:
            current_question["text"] += " " + text

    for subj in subjects:
        for q in subj["questions"]:
            opts = q["options"]
            if len(opts) != 4:
                errors.append(
                    f"[{subj['name']} Q{q['_qnum']}] Expected 4 options, got {len(opts)}"
                )
                continue
            correct = [o for o in opts if o["is_correct"]]
            if len(correct) == 0:
                errors.append(f"[{subj['name']} Q{q['_qnum']}] No bold option")
            elif len(correct) > 1:
                errors.append(f"[{subj['name']} Q{q['_qnum']}] Multiple bold options")

    if not subjects:
        errors.append("No SUBJECT headings found.")

    return {"subjects": subjects, "errors": errors}


def save_paper_to_exam(extracted: dict, exam: Examination) -> None:
    for s in list(exam.subjects):
        db.session.delete(s)
    db.session.flush()

    for s_idx, subj in enumerate(extracted["subjects"]):
        subject = Subject(
            exam_id=exam.id, name=subj["name"][:120],
            order_index=s_idx, marks_per_question=1,
        )
        db.session.add(subject)
        db.session.flush()
        for q_idx, q in enumerate(subj["questions"]):
            question = Question(
                subject_id=subject.id, text=q["text"], order_index=q_idx,
            )
            db.session.add(question)
            db.session.flush()
            for o_idx, o in enumerate(q["options"]):
                db.session.add(Option(
                    question_id=question.id, text=o["text"],
                    is_correct=o["is_correct"], order_index=o_idx,
                ))
    db.session.commit()


# ---------------------- RANDOMIZATION ----------------------

def build_attempt_question_order(exam, attempt) -> tuple[list, dict]:
    """
    Build and persist question + option order for a NEW attempt.
    Returns (list_of_questions_in_order, {question_id: [option_ids_in_order]}).
    """
    all_questions = []
    for subject in exam.subjects:
        all_questions.extend(subject.questions)

    if exam.randomize_questions:
        random.shuffle(all_questions)

    if exam.questions_per_student and exam.questions_per_student < len(all_questions):
        all_questions = all_questions[: exam.questions_per_student]

    option_map = {}
    for q in all_questions:
        opts = sorted(q.options, key=lambda o: o.order_index)
        ids = [o.id for o in opts]
        if exam.randomize_options:
            random.shuffle(ids)
        option_map[q.id] = ids

    attempt.question_order_json = json.dumps([q.id for q in all_questions])
    attempt.option_orders_json = json.dumps(option_map)
    return all_questions, option_map


def get_attempt_question_order(exam, attempt) -> tuple[list, dict]:
    """Read persisted order. If missing, build once and persist."""
    if not attempt.question_order_json or not attempt.option_orders_json:
        return build_attempt_question_order(exam, attempt)
    try:
        qids = json.loads(attempt.question_order_json)
        omap_raw = json.loads(attempt.option_orders_json)
        omap = {int(k): list(v) for k, v in omap_raw.items()}
    except Exception:
        return build_attempt_question_order(exam, attempt)

    qmap = {q.id: q for q in Question.query.filter(Question.id.in_(qids)).all()}
    ordered = [qmap[i] for i in qids if i in qmap]
    return ordered, omap


def get_options_in_attempt_order(question, option_order_map) -> list:
    """Return the options for a question in the student's persisted order."""
    ids = option_order_map.get(question.id)
    if not ids:
        return sorted(question.options, key=lambda o: o.order_index)
    omap = {o.id: o for o in question.options}
    ordered = [omap[i] for i in ids if i in omap]
    # Defensive: if IDs got out of sync (DB edited), fall back to DB order
    if len(ordered) != len(question.options):
        return sorted(question.options, key=lambda o: o.order_index)
    return ordered


# ---------------------- SCORING ----------------------

def compute_results(attempt: ExamAttempt) -> dict:
    exam = attempt.exam
    answers_by_q = {a.question_id: a for a in attempt.answers}

    subject_rows = []
    total_correct = total_wrong = total_unattempted = 0
    total_obtained = 0
    total_max = 0

    for subject in exam.subjects:
        subj_obtained = 0
        subj_max = 0
        correct = wrong = unattempted = 0

        for question in subject.questions:
            subj_max += subject.marks_per_question
            ans = answers_by_q.get(question.id)
            if ans is None or ans.option_id is None or ans.is_timeout:
                unattempted += 1
                continue
            correct_opt = next((o for o in question.options if o.is_correct), None)
            if correct_opt and ans.option_id == correct_opt.id:
                correct += 1
                subj_obtained += subject.marks_per_question
            else:
                wrong += 1

        total_correct += correct
        total_wrong += wrong
        total_unattempted += unattempted
        total_obtained += subj_obtained
        total_max += subj_max
        subject_rows.append({
            "name": subject.name, "obtained": subj_obtained, "max": subj_max,
            "correct": correct, "wrong": wrong, "unattempted": unattempted,
        })

    percentage = round((total_obtained / total_max * 100), 2) if total_max else 0.0
    return {
        "subjects": subject_rows,
        "total_questions": total_correct + total_wrong + total_unattempted,
        "correct": total_correct, "wrong": total_wrong,
        "unattempted": total_unattempted,
        "obtained": total_obtained, "max": total_max,
        "percentage": percentage,
    }


# ---------------------- EXCEL EXPORT ----------------------

HEADER_FILL = PatternFill("solid", fgColor="2563EB")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
THIN = Side(style="thin", color="D0D5DD")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def build_results_workbook(exam: Examination) -> BytesIO:
    attempts = (
        ExamAttempt.query.filter_by(exam_id=exam.id, is_submitted=True)
        .join(Student).order_by(Student.name).all()
    )
    subjects = list(exam.subjects)
    base_cols = ["Student Name", "Test Title", "Test Code"]
    subj_cols = []
    for s in subjects:
        subj_cols.append(f"{s.name} (Obtained)")
        subj_cols.append(f"{s.name} (Max)")
    tail_cols = [
        "Correct", "Wrong", "Unattempted",
        "Obtained Marks", "Total Marks", "Percentage (%)", "Submitted At",
    ]
    headers = base_cols + subj_cols + tail_cols

    wb = Workbook()
    ws = wb.active
    ws.title = "Results"

    for c_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=c_idx, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
    ws.row_dimensions[1].height = 32

    for r_idx, att in enumerate(attempts, start=2):
        res = compute_results(att)
        row = [att.student.name, exam.title, exam.code]
        subj_map = {s["name"]: s for s in res["subjects"]}
        for s in subjects:
            sr = subj_map.get(s.name, {"obtained": 0, "max": 0})
            row.append(sr["obtained"])
            row.append(sr["max"])
        row += [
            res["correct"], res["wrong"], res["unattempted"],
            res["obtained"], res["max"], res["percentage"],
            att.submitted_at.strftime("%Y-%m-%d %H:%M:%S") if att.submitted_at else "",
        ]
        for c_idx, val in enumerate(row, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.border = BORDER
            cell.alignment = Alignment(horizontal="center", vertical="center")

    for c_idx, h in enumerate(headers, start=1):
        ws.column_dimensions[get_column_letter(c_idx)].width = max(12, min(32, len(h) + 4))

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(1, ws.max_row)}"

    bio = BytesIO()
    wb.save(bio)
    bio.seek(0)
    return bio
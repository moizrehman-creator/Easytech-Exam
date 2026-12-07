"""
Convert a quiz bank DOCX (with 'Answer: X) ...' lines) into the format
the exam parser expects:
  - SUBJECT: NAME headings
  - Q1. question text
  - A) option ... D) option
  - ONLY the correct option body is BOLD

Usage:
  python new.py                          (uses default input/output)
  python new.py input.docx               (default output name)
  python new.py input.docx output.docx   (full control)
"""
import os
import re
import sys
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH


# ------------- Regexes -------------
SUBJECT_SECTION_RE = re.compile(r"^\s*SECTION\s+[A-Z]\s*[:\-]\s*(.+?)\s*$", re.IGNORECASE)
QUESTION_RE = re.compile(r"^\s*Q\s*(\d+)\s*[\.\)\:]\s*(.+)$", re.IGNORECASE)
OPTION_RE = re.compile(r"^\s*([A-Da-d])\s*[\)\.\:]\s*(.+)$")
ANSWER_RE = re.compile(r"^\s*Answer\s*[:\-]\s*([A-Da-d])\s*[\)\.\:]?\s*(.*)$", re.IGNORECASE)


def clean(text):
    return re.sub(r"\s+", " ", text).strip()


def parse_quiz_bank(path):
    doc = Document(path)
    subjects = []
    current_subject = None
    current_question = None

    for para in doc.paragraphs:
        raw = "".join(r.text for r in para.runs)
        text = clean(raw)
        if not text:
            continue

        m_subj = SUBJECT_SECTION_RE.match(text)
        if m_subj:
            name = m_subj.group(1).strip()
            name = re.sub(r"\s+EXAMINATION\s*$", "", name, flags=re.IGNORECASE).strip()
            current_subject = {"name": name, "questions": []}
            subjects.append(current_subject)
            current_question = None
            continue

        m_q = QUESTION_RE.match(text)
        if m_q:
            if current_subject is None:
                current_subject = {"name": "GENERAL", "questions": []}
                subjects.append(current_subject)
            current_question = {
                "text": m_q.group(2).strip(),
                "options": [],
                "correct": None,
            }
            current_subject["questions"].append(current_question)
            continue

        m_a = ANSWER_RE.match(text)
        if m_a and current_question is not None:
            current_question["correct"] = m_a.group(1).upper()
            continue

        m_o = OPTION_RE.match(text)
        if m_o and current_question is not None:
            current_question["options"].append({
                "letter": m_o.group(1).upper(),
                "text": m_o.group(2).strip(),
            })
            continue

        if current_question is not None and not current_question["options"]:
            current_question["text"] += " " + text

    for subj in subjects:
        for i, q in enumerate(subj["questions"], 1):
            if len(q["options"]) != 4:
                print(f"⚠️  [{subj['name']} Q{i}] has {len(q['options'])} options (need 4)")
            if q["correct"] not in ("A", "B", "C", "D"):
                print(f"⚠️  [{subj['name']} Q{i}] missing/invalid answer")

    return subjects


def write_formatted_docx(subjects, out_path, title="Examination Paper"):
    doc = Document()

    t = doc.add_paragraph()
    tr = t.add_run(title)
    tr.bold = True
    tr.font.size = Pt(16)
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for subj in subjects:
        sp = doc.add_paragraph()
        sr = sp.add_run(f"SUBJECT: {subj['name'].upper()}")
        sr.bold = True
        sr.font.size = Pt(14)
        sp.paragraph_format.space_before = Pt(16)
        sp.paragraph_format.space_after = Pt(8)

        for n, q in enumerate(subj["questions"], 1):
            qp = doc.add_paragraph()
            qr = qp.add_run(f"Q{n}. {q['text']}")
            qr.font.size = Pt(11)
            qp.paragraph_format.space_before = Pt(8)

            for opt in q["options"]:
                op = doc.add_paragraph()
                op.paragraph_format.left_indent = Pt(18)
                prefix = op.add_run(f"{opt['letter']}) ")
                prefix.bold = False
                body = op.add_run(opt["text"])
                body.bold = (opt["letter"] == q["correct"])

    doc.save(out_path)
    print(f"\n✅ Wrote: {out_path}")
    print(f"   Subjects: {len(subjects)}")
    for s in subjects:
        print(f"     • {s['name']}: {len(s['questions'])} questions")


def main():
    # Defaults
    default_in = "ICT_C_Programming_Quiz_Bank.docx"
    default_out = "exam_paper_formatted.docx"

    if len(sys.argv) >= 2:
        inp = sys.argv[1]
        out = sys.argv[2] if len(sys.argv) > 2 else default_out
    else:
        inp = default_in
        out = default_out
        if not os.path.exists(inp):
            print(f"❌ Default input '{inp}' not found in current folder.")
            print("Usage: python new.py <input.docx> [output.docx]")
            print("Example: python new.py ICT_C_Programming_Quiz_Bank.docx exam_paper_formatted.docx")
            sys.exit(1)
        print(f"ℹ️  No arguments — using default: {inp}")

    if not os.path.exists(inp):
        print(f"❌ Input file not found: {inp}")
        sys.exit(1)

    print(f"📖 Reading: {inp}")
    subjects = parse_quiz_bank(inp)
    total = sum(len(s["questions"]) for s in subjects)
    print(f"   Found {len(subjects)} subject(s), {total} question(s)")

    write_formatted_docx(subjects, out, title="ICT & C Programming Examination")


if __name__ == "__main__":
    main()
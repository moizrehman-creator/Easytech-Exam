"""Generate a sample MCQ exam DOCX formatted for the exam system parser.

Format rules the parser expects:
  - 'SUBJECT: NAME' as a subject heading
  - 'Q1. question text' for each question
  - 'A) option' ... 'D) option' for exactly 4 options
  - The correct option must have BOLD formatting (run.bold = True)
"""
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH


def add_subject(doc, name):
    p = doc.add_paragraph()
    r = p.add_run(f"SUBJECT: {name}")
    r.bold = True
    r.font.size = Pt(14)
    p.paragraph_format.space_before = Pt(16)
    p.paragraph_format.space_after = Pt(8)


def add_question(doc, number, text, options, correct_letter):
    """options = list of 4 strings; correct_letter in 'ABCD'."""
    qp = doc.add_paragraph()
    qr = qp.add_run(f"Q{number}. {text}")
    qr.font.size = Pt(11)
    qp.paragraph_format.space_before = Pt(8)

    for i, opt in enumerate(options):
        letter = "ABCD"[i]
        op = doc.add_paragraph()
        op.paragraph_format.left_indent = Pt(18)
        prefix = op.add_run(f"{letter}) ")
        prefix.bold = False
        body = op.add_run(opt)
        # Bold ONLY the body of the correct option, exactly like the parser looks for
        body.bold = (letter == correct_letter)


def build():
    doc = Document()

    # Title
    title = doc.add_paragraph()
    tr = title.add_run("Python Backend Developer — Sample MCQ Examination")
    tr.bold = True
    tr.font.size = Pt(16)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # ---------------- SUBJECT 1 ----------------
    add_subject(doc, "PYTHON FUNDAMENTALS")

    add_question(doc, 1,
        "Which keyword is used to define a function in Python?",
        ["func", "def", "function", "lambda"], "B")

    add_question(doc, 2,
        "What is the output of len([1, 2, 3, 4, 5])?",
        ["4", "5", "6", "Error"], "B")

    add_question(doc, 3,
        "Which data type is immutable in Python?",
        ["list", "dict", "tuple", "set"], "C")

    add_question(doc, 4,
        "What does the 'self' parameter represent in a class method?",
        ["The class itself", "The current instance", "A module", "A global variable"], "B")

    add_question(doc, 5,
        "Which of the following is the correct way to open a file for reading in Python?",
        ['open("f.txt", "w")', 'open("f.txt", "r")', 'open("f.txt", "a")', 'open("f.txt", "x")'], "B")

    add_question(doc, 6,
        "What is the result of 2 ** 3 in Python?",
        ["6", "8", "9", "23"], "B")

    add_question(doc, 7,
        "Which statement is used to handle exceptions in Python?",
        ["if/else", "try/except", "for/while", "switch/case"], "B")

    add_question(doc, 8,
        "What is the output of 'bool([])'?",
        ["True", "False", "None", "Error"], "B")

    # ---------------- SUBJECT 2 ----------------
    add_subject(doc, "FLASK & WEB BACKEND")

    add_question(doc, 1,
        "Which command creates a virtual environment in Python 3.12?",
        ["python -m virtualenv env", "python -m venv env", "pip install venv", "python create env"], "B")

    add_question(doc, 2,
        "In Flask, which object is used to access incoming request data?",
        ["session", "g", "request", "current_app"], "C")

    add_question(doc, 3,
        "Which HTTP method should be used to submit sensitive login credentials?",
        ["GET", "POST", "PUT", "HEAD"], "B")

    add_question(doc, 4,
        "What does the '@app.route()' decorator do in Flask?",
        ["Starts the server", "Maps a URL to a view function", "Creates a database", "Loads templates"], "B")

    add_question(doc, 5,
        "Which Flask extension provides CSRF protection?",
        ["Flask-Security", "Flask-WTF", "Flask-Login", "Flask-Mail"], "B")

    add_question(doc, 6,
        "Which SQLAlchemy method retrieves a single record or returns 404 in Flask?",
        ["query.first()", "get_or_404()", "query.one()", "session.get()"], "B")

    add_question(doc, 7,
        "In Flask, where is the secret key typically stored for security?",
        ["In templates", "In app.py directly", "In an environment variable", "In the database"], "C")

    add_question(doc, 8,
        "What is the default port Flask development server listens on?",
        ["8000", "5000", "8080", "3000"], "B")

    # ---------------- SUBJECT 3 ----------------
    add_subject(doc, "DATABASE & SQL")

    add_question(doc, 1,
        "Which SQL statement is used to retrieve data from a database?",
        ["GET", "SELECT", "RETRIEVE", "FIND"], "B")

    add_question(doc, 2,
        "In SQLAlchemy, what does a ForeignKey represent?",
        ["A primary key", "A link to another table's row", "A unique index", "A database trigger"], "B")

    add_question(doc, 3,
        "Which SQLite command lists all tables in the database?",
        ["SHOW TABLES", ".tables", "LIST TABLES", "SELECT * TABLES"], "B")

    add_question(doc, 4,
        "What is the purpose of a database index?",
        ["Encrypt data", "Speed up queries", "Store backups", "Manage transactions"], "B")

    add_question(doc, 5,
        "Which clause is used to filter rows in an SQL query?",
        ["HAVING", "WHERE", "GROUP", "ORDER"], "B")

    add_question(doc, 6,
        "What does ACID stand for in database transactions?",
        ["Atomicity, Consistency, Isolation, Durability",
         "Access, Control, Integrity, Dependency",
         "Aggregation, Concurrency, Index, Data",
         "Atomic, Cached, Indexed, Deduplicated"], "A")

    add_question(doc, 7,
        "In SQLAlchemy ORM, which method saves a new object to the database?",
        ["save()", "commit()", "session.add()", "insert()"], "C")

    add_question(doc, 8,
        "Which constraint ensures a column cannot contain NULL values?",
        ["UNIQUE", "NOT NULL", "CHECK", "DEFAULT"], "B")

    # ---------------- SUBJECT 4 ----------------
    add_subject(doc, "SECURITY & BEST PRACTICES")

    add_question(doc, 1,
        "Which hashing algorithm is recommended for storing passwords?",
        ["MD5", "SHA-1", "bcrypt", "DES"], "C")

    add_question(doc, 2,
        "What is SQL injection?",
        ["A database backup technique",
         "A technique to insert malicious SQL via user input",
         "A way to index tables",
         "A type of SQL JOIN"], "B")

    add_question(doc, 3,
        "Which library does Werkzeug provide for secure password hashing?",
        ["werkzeug.security", "werkzeug.crypto", "werkzeug.auth", "werkzeug.hash"], "A")

    add_question(doc, 4,
        "What is the purpose of a CSRF token?",
        ["Encrypt data in transit",
         "Prevent cross-site request forgery",
         "Speed up forms",
         "Authenticate the server"], "B")

    add_question(doc, 5,
        "Which header helps prevent cross-site scripting (XSS) in modern browsers?",
        ["Content-Security-Policy", "Accept-Encoding", "User-Agent", "Referer"], "A")

    add_question(doc, 6,
        "What does HTTPS provide over HTTP?",
        ["Compression", "Encryption in transit", "Faster speed", "Smaller headers"], "B")

    add_question(doc, 7,
        "Which of the following is a secure way to store a secret key?",
        ["Hard-code in source",
         "Commit to GitHub",
         "Environment variable / .env file",
         "Put in HTML comments"], "C")

    add_question(doc, 8,
        "What should you validate on the server for uploaded files?",
        ["Only the file name",
         "Only the MIME type",
         "File extension, size, and content",
         "Nothing — trust the client"], "C")

    doc.save("Python_Backend_Exam.docx")
    print("✅ Created Python_Backend_Exam.docx")
    print("   4 subjects × 8 questions = 32 questions")


if __name__ == "__main__":
    build()
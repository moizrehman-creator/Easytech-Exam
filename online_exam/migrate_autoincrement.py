"""Convert exam_attempts.id (and other tables) to AUTOINCREMENT so SQLite
never reuses deleted IDs. Prevents orphaned monitoring sessions from blocking
new attempts.

⚠️ Backup first: cp instance/exam.db instance/exam.db.backup
"""
from app import app, db
from sqlalchemy import text

TABLES = [
    # (table_name, create_sql, columns_in_order)
    (
        "exam_attempts",
        """CREATE TABLE exam_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL UNIQUE,
            exam_id INTEGER NOT NULL,
            started_at DATETIME,
            submitted_at DATETIME,
            current_question_index INTEGER,
            current_question_started_at DATETIME,
            is_submitted BOOLEAN,
            question_order_json TEXT,
            option_orders_json TEXT,
            timer_started_at DATETIME,
            FOREIGN KEY(student_id) REFERENCES students (id),
            FOREIGN KEY(exam_id) REFERENCES examinations (id)
        )""",
        ["id", "student_id", "exam_id", "started_at", "submitted_at",
         "current_question_index", "current_question_started_at", "is_submitted",
         "question_order_json", "option_orders_json", "timer_started_at"],
    ),
    (
        "students",
        """CREATE TABLE students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name VARCHAR(120) NOT NULL,
            normalized_name VARCHAR(120) NOT NULL,
            exam_id INTEGER NOT NULL,
            created_at DATETIME,
            FOREIGN KEY(exam_id) REFERENCES examinations (id)
        )""",
        ["id", "name", "normalized_name", "exam_id", "created_at"],
    ),
    (
        "examinations",
        """CREATE TABLE examinations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title VARCHAR(200) NOT NULL,
            description TEXT,
            code VARCHAR(32) NOT NULL UNIQUE,
            start_at DATETIME,
            end_at DATETIME,
            duration_min INTEGER,
            question_timer_enabled BOOLEAN,
            seconds_per_question INTEGER,
            status VARCHAR(16),
            is_frozen BOOLEAN,
            created_at DATETIME,
            randomize_questions BOOLEAN,
            randomize_options BOOLEAN,
            questions_per_student INTEGER,
            violation_threshold INTEGER,
            auto_submit_on_violation BOOLEAN,
            require_fullscreen BOOLEAN
        )""",
        ["id", "title", "description", "code", "start_at", "end_at", "duration_min",
         "question_timer_enabled", "seconds_per_question", "status", "is_frozen",
         "created_at", "randomize_questions", "randomize_options",
         "questions_per_student", "violation_threshold",
         "auto_submit_on_violation", "require_fullscreen"],
    ),
]

with app.app_context():
    print("🔄 Converting tables to AUTOINCREMENT...")
    print("   (Backup should already be at instance/exam.db.backup)\n")

    # Disable foreign keys for the swap
    db.session.execute(text("PRAGMA foreign_keys = OFF"))

    for table, create_sql, cols in TABLES:
        # Check if already has AUTOINCREMENT
        row = db.session.execute(text(
            f"SELECT sql FROM sqlite_master WHERE type='table' AND name='{table}'"
        )).first()
        if not row:
            print(f"⏭  {table}: table not found, skipping")
            continue
        if "AUTOINCREMENT" in row[0]:
            print(f"⏭  {table}: already AUTOINCREMENT, skipping")
            continue

        old = f"_{table}_old"
        print(f"🔄 {table}: recreating with AUTOINCREMENT...")

        db.session.execute(text(f'ALTER TABLE "{table}" RENAME TO "{old}"'))
        db.session.execute(text(create_sql))
        col_list = ", ".join(f'"{c}"' for c in cols)
        db.session.execute(text(
            f'INSERT INTO "{table}" ({col_list}) SELECT {col_list} FROM "{old}"'
        ))
        db.session.execute(text(f'DROP TABLE "{old}"'))

        # Recreate indexes
        if table == "exam_attempts":
            db.session.execute(text(
                f'CREATE INDEX IF NOT EXISTS ix_{table}_student_id ON "{table}" (student_id)'
            ))
            db.session.execute(text(
                f'CREATE INDEX IF NOT EXISTS ix_{table}_exam_id ON "{table}" (exam_id)'
            ))
        elif table == "students":
            db.session.execute(text(
                f'CREATE INDEX IF NOT EXISTS ix_{table}_exam_id ON "{table}" (exam_id)'
            ))
            db.session.execute(text(
                f'CREATE INDEX IF NOT EXISTS ix_{table}_normalized_name ON "{table}" (normalized_name)'
            ))
        elif table == "examinations":
            db.session.execute(text(
                f'CREATE INDEX IF NOT EXISTS ix_{table}_code ON "{table}" (code)'
            ))

        print(f"✅ {table} done")

    db.session.execute(text("PRAGMA foreign_keys = ON"))
    db.session.commit()
    print("\n🎉 All done. Restart the app.")
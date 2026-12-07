"""One-time safe migration. Run ONCE after updating models.py.
Adds new tables + columns to existing SQLite without deleting data."""
from app import app, db
from sqlalchemy import text, inspect

NEW_COLUMNS = {
    "examinations": [
        ("randomize_questions", "BOOLEAN DEFAULT 0"),
        ("randomize_options", "BOOLEAN DEFAULT 0"),
        ("questions_per_student", "INTEGER DEFAULT NULL"),
        ("violation_threshold", "INTEGER DEFAULT 3"),
        ("auto_submit_on_violation", "BOOLEAN DEFAULT 0"),
        ("require_fullscreen", "BOOLEAN DEFAULT 1"),
    ],
    "exam_attempts": [
        ("question_order_json", "TEXT DEFAULT NULL"),
        ("option_orders_json", "TEXT DEFAULT NULL"),
        ("timer_started_at", "DATETIME DEFAULT NULL"),   # <-- ADD
    ],
}

with app.app_context():
    db.create_all()  # creates the 4 new proctoring tables
    insp = inspect(db.engine)
    for table, cols in NEW_COLUMNS.items():
        existing = {c["name"] for c in insp.get_columns(table)}
        for name, ddl in cols:
            if name not in existing:
                db.session.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
                print(f"✅ Added {table}.{name}")
            else:
                print(f"⏭  {table}.{name} already exists")
    db.session.commit()
    print("\n🎉 Migration complete. Existing data preserved.")
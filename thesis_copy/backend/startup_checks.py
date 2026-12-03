"""Backend readiness checks for the desktop session."""

from backend.data.database import DatabaseHandler
from backend.data.database_schema import SCHEMA_STATEMENTS


def check_database():
    database = DatabaseHandler()
    try:
        required = {
            statement.split(chr(96), 2)[1]
            for statement in SCHEMA_STATEMENTS
            if statement.startswith("CREATE TABLE ")
        }
        database.cursor.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE'"
        )
        missing = required - {row[0] for row in database.cursor.fetchall()}
        if missing:
            raise RuntimeError("Database schema is missing tables: " + ", ".join(sorted(missing)))
        for query in (
            "SELECT BIRTHDAY, curriculum_id, student_type FROM student_information LIMIT 0",
            "SELECT curriculum_id, is_active FROM curriculum_regular LIMIT 0",
            "SELECT grade_status, appraised_at FROM appraised_curriculum LIMIT 0",
            "SELECT password_hash, is_active FROM studgrade_pass LIMIT 0",
        ):
            database.cursor.execute(query)
            database.cursor.fetchall()
    finally:
        database.close_db_connection()

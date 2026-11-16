import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "notifications.db"


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
                appointment_id INTEGER NOT NULL UNIQUE,
                patient_id INTEGER NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('published', 'failed')),
                sns_message_id TEXT,
                error_description TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

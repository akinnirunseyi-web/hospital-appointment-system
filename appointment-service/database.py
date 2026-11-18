import os
import sqlite3
from pathlib import Path

DATABASE = Path(
    os.getenv(
        "DATABASE_PATH",
        str(Path(__file__).parent / "appointments.db")
    )
)


def get_connection():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    connection = get_connection()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS slots (
                slot_id INTEGER PRIMARY KEY,
                doctor_id INTEGER NOT NULL,
                starts_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'available'
                    CHECK (status IN ('available', 'booked'))
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS appointments (
                appointment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id INTEGER NOT NULL,
                slot_id INTEGER NOT NULL,
                doctor_id INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'confirmed'
                    CHECK (status IN ('confirmed', 'cancelled')),
                created_at TEXT NOT NULL,
                FOREIGN KEY (slot_id) REFERENCES slots(slot_id)
            )
        """)

        connection.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            unique_confirmed_slot
            ON appointments(slot_id)
            WHERE status = 'confirmed'
        """)

        connection.executemany("""
            INSERT OR IGNORE INTO slots
                (slot_id, doctor_id, starts_at, status)
            VALUES (?, ?, ?, 'available')
        """, [
            (101, 10, "2026-12-01T14:00:00Z"),
            (102, 10, "2026-12-01T15:00:00Z"),
            (103, 11, "2026-12-02T09:00:00Z"),
            (104, 11, "2026-12-02T10:00:00Z"),
            (105, 12, "2026-12-03T13:00:00Z")
        ])

        connection.commit()

    finally:
        connection.close()


if __name__ == "__main__":
    init_db()
    print("Appointment database initialized successfully!")

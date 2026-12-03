import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEMO_DOCTORS = {
    10: "Dr. Maya Chen",
    11: "Dr. Jordan Patel",
    12: "Dr. Amara Okafor",
}

DATABASE = Path(
    os.getenv(
        "DATABASE_PATH",
        str(Path(__file__).parent / "appointments.db"),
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

        today = datetime.now(timezone.utc)
        last_demo_date = datetime(2027, 1, 31, tzinfo=timezone.utc).date()
        days_remaining = (last_demo_date - today.date()).days
        demo_slots = []

        for day_offset in range(1, days_remaining + 1):
            day = today + timedelta(days=day_offset)

            if day.weekday() >= 5:
                continue

            for doctor_id in DEMO_DOCTORS:
                # These UTC hours are 9, 10, and 11 a.m. and 2 p.m. EST.
                for hour in (14, 15, 16, 19):
                    starts_at = day.replace(
                        hour=hour, minute=0, second=0, microsecond=0
                    )
                    demo_slots.append({
                        "doctor_id": doctor_id,
                        "starts_at": starts_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    })

        connection.executemany("""
            INSERT INTO slots (doctor_id, starts_at, status)
            SELECT :doctor_id, :starts_at, 'available'
            WHERE NOT EXISTS (
                SELECT 1 FROM slots
                WHERE doctor_id = :doctor_id AND starts_at = :starts_at
            )
        """, demo_slots)

        connection.commit()

    finally:
        connection.close()


if __name__ == "__main__":
    init_db()
    print("Appointment database initialized successfully!")
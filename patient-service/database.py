import os
import sqlite3
from pathlib import Path

DATABASE = Path(
    os.getenv(
        "DATABASE_PATH",
        str(Path(__file__).parent / "patients.db")
    )
)

def get_connection():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection

def init_db():
    connection = get_connection()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                phone TEXT NOT NULL
            )
        """)
        connection.commit()
    finally:
        connection.close()

if __name__ == "__main__":
    init_db()
    print("Patient database initialized successfully!")

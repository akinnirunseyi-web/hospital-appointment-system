import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import app


def test_health_endpoint():
    client = app.test_client()
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "healthy"}


def test_list_notifications_endpoint():
    client = app.test_client()
    response = client.get("/notifications")

    assert response.status_code == 200
    assert isinstance(response.get_json(), list)


def test_notification_not_found():
    client = app.test_client()
    response = client.get("/notifications/999999999")

    assert response.status_code == 404


def test_create_notification_missing_fields():
    client = app.test_client()
    response = client.post("/notifications", json={})

    assert response.status_code == 400
    assert response.get_json() == {"error": "Missing required fields"}


def test_create_notification_mock_sns_success(monkeypatch, tmp_path):
    import sqlite3
    import sns_client
    import app as app_module

    db_path = tmp_path / "test_notifications.db"

    def test_connection():
        connection = sqlite3.connect(db_path)
        connection.row_factory = sqlite3.Row
        return connection

    with test_connection() as connection:
        connection.execute("""
            CREATE TABLE notifications (
                notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
                appointment_id INTEGER NOT NULL UNIQUE,
                patient_id INTEGER NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL,
                sns_message_id TEXT,
                error_description TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

    monkeypatch.setattr(
        sns_client,
        "publish_notification",
        lambda message: "mock-sns-message-123"
    )
    monkeypatch.setattr(app_module, "get_connection", test_connection)

    client = app.test_client()
    response = client.post("/notifications", json={
        "appointment_id": 501,
        "patient_id": 1,
        "message": "Test appointment confirmation"
    })

    assert response.status_code == 201
    assert response.get_json()["status"] == "published"
    assert response.get_json()["sns_message_id"] == "mock-sns-message-123"


def test_create_notification_mock_sns_failure(monkeypatch, tmp_path):
    import sqlite3
    import sns_client
    import app as app_module

    db_path = tmp_path / "failure_test.db"

    def test_connection():
        connection = sqlite3.connect(db_path)
        connection.row_factory = sqlite3.Row
        return connection

    with test_connection() as connection:
        connection.execute("""
            CREATE TABLE notifications (
                notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
                appointment_id INTEGER NOT NULL UNIQUE,
                patient_id INTEGER NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL,
                sns_message_id TEXT,
                error_description TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

    def mock_publish_failure(message):
        raise RuntimeError("Simulated SNS failure")

    monkeypatch.setattr(
        sns_client, "publish_notification", mock_publish_failure
    )
    monkeypatch.setattr(app_module, "get_connection", test_connection)

    client = app.test_client()
    response = client.post("/notifications", json={
        "appointment_id": 502,
        "patient_id": 1,
        "message": "Test failed notification"
    })

    assert response.status_code == 503
    data = response.get_json()
    assert data["status"] == "failed"
    assert data["error"] == "SNS publication failed"

    with test_connection() as connection:
        saved = connection.execute(
            "SELECT status FROM notifications WHERE appointment_id = 502"
        ).fetchone()

    assert saved is not None
    assert saved["status"] == "failed"


def test_duplicate_notification_does_not_republish(monkeypatch, tmp_path):
    import sqlite3
    import sns_client
    import app as app_module

    db_path = tmp_path / "duplicate_test.db"

    def test_connection():
        connection = sqlite3.connect(db_path)
        connection.row_factory = sqlite3.Row
        return connection

    with test_connection() as connection:
        connection.execute("""
            CREATE TABLE notifications (
                notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
                appointment_id INTEGER NOT NULL UNIQUE,
                patient_id INTEGER NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL,
                sns_message_id TEXT,
                error_description TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

    publish_calls = []

    def mock_publish(message):
        publish_calls.append(message)
        return "mock-sns-123"

    monkeypatch.setattr(sns_client, "publish_notification", mock_publish)
    monkeypatch.setattr(app_module, "get_connection", test_connection)

    client = app.test_client()
    payload = {
        "appointment_id": 503,
        "patient_id": 1,
        "message": "Appointment confirmed"
    }

    first = client.post("/notifications", json=payload)
    second = client.post("/notifications", json=payload)

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.get_json()["notification_id"] == second.get_json()["notification_id"]
    assert len(publish_calls) == 1

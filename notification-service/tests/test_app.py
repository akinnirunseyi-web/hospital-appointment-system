import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import app

import sqlite3
import pytest
import app as app_module
import database


@pytest.fixture
def test_db(monkeypatch, tmp_path):
    db_path = tmp_path / "notifications_test.db"

    def test_connection():
        connection = sqlite3.connect(db_path)
        connection.row_factory = sqlite3.Row
        return connection

    monkeypatch.setattr(
        app_module, "get_connection", test_connection
    )
    monkeypatch.setattr(
        database, "get_connection", test_connection
    )

    database.init_db()

    return test_connection


def test_health_endpoint(test_db):
    client = app.test_client()
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "healthy"}



def test_list_notifications_endpoint(test_db, monkeypatch):
    import sns_client

    monkeypatch.setattr(
        sns_client,
        "publish_notification",
        lambda message: "mock-sns-list-123"
    )

    client = app.test_client()

    # An empty database should return an empty list.
    empty_response = client.get("/notifications")
    assert empty_response.status_code == 200
    assert empty_response.get_json() == []

    # Create a notification.
    created = client.post("/notifications", json={
        "appointment_id": 506,
        "patient_id": 1,
        "message": "Appointment reminder"
    })

    assert created.status_code == 201
    notification_id = created.get_json()["notification_id"]

    # Verify the notification appears in the list.
    response = client.get("/notifications")

    assert response.status_code == 200

    notifications = response.get_json()
    assert len(notifications) == 1

    notification = notifications[0]
    assert notification["notification_id"] == notification_id
    assert notification["appointment_id"] == 506
    assert notification["status"] == "published"
    assert notification["sns_message_id"] == "mock-sns-list-123"



def test_notification_not_found(test_db):
    client = app.test_client()
    response = client.get("/notifications/999999999")

    assert response.status_code == 404


def test_create_notification_missing_fields(test_db):
    client = app.test_client()
    response = client.post("/notifications", json={})

    assert response.status_code == 400
    assert response.get_json() == {"error": "Missing required fields"}



def test_create_notification_mock_sns_success(monkeypatch, test_db):
    import sns_client

    monkeypatch.setattr(
        sns_client,
        "publish_notification",
        lambda message: "mock-sns-message-123"
    )

    client = app.test_client()

    response = client.post("/notifications", json={
        "appointment_id": 501,
        "patient_id": 1,
        "message": "Test appointment confirmation"
    })

    assert response.status_code == 201

    data = response.get_json()
    assert data["status"] == "published"
    assert data["sns_message_id"] == "mock-sns-message-123"

    with test_db() as connection:
        saved = connection.execute(
            "SELECT * FROM notifications WHERE appointment_id = ?",
            (501,)
        ).fetchone()

    assert saved is not None
    assert saved["status"] == "published"
    assert saved["sns_message_id"] == "mock-sns-message-123"




def test_create_notification_mock_sns_failure(monkeypatch, test_db):
    import sns_client

    def mock_publish_failure(message):
        raise RuntimeError("Simulated SNS failure")

    monkeypatch.setattr(
        sns_client,
        "publish_notification",
        mock_publish_failure
    )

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

    with test_db() as connection:
        saved = connection.execute(
            "SELECT status, error_description FROM notifications "
            "WHERE appointment_id = ?",
            (502,)
        ).fetchone()

    assert saved is not None
    assert saved["status"] == "failed"
    assert saved["error_description"] == "SNS publication failed"




def test_duplicate_notification_does_not_republish(monkeypatch, test_db):
    import sns_client

    publish_calls = []

    def mock_publish(message):
        publish_calls.append(message)
        return "mock-sns-123"

    monkeypatch.setattr(
        sns_client, "publish_notification", mock_publish
    )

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

    first_data = first.get_json()
    second_data = second.get_json()

    assert first_data["notification_id"] == second_data["notification_id"]
    assert len(publish_calls) == 1

    with test_db() as connection:
        records = connection.execute(
            "SELECT * FROM notifications WHERE appointment_id = ?",
            (503,)
        ).fetchall()

    assert len(records) == 1
    assert records[0]["status"] == "published"


def test_get_existing_notification(monkeypatch, test_db):
    import sns_client

    monkeypatch.setattr(
        sns_client,
        "publish_notification",
        lambda message: "mock-sns-retrieval-123"
    )

    client = app.test_client()

    # Create a notification.
    created = client.post("/notifications", json={
        "appointment_id": 504,
        "patient_id": 1,
        "message": "Appointment confirmed"
    })

    assert created.status_code == 201

    notification_id = created.get_json()["notification_id"]

    # Retrieve the notification by its ID.
    response = client.get(f"/notifications/{notification_id}")

    assert response.status_code == 200

    data = response.get_json()

    assert data["notification_id"] == notification_id
    assert data["appointment_id"] == 504
    assert data["status"] == "published"
    assert data["sns_message_id"] == "mock-sns-retrieval-123"

    # Verify the notification is persisted in SQLite.
    with test_db() as connection:
        saved = connection.execute(
            "SELECT * FROM notifications WHERE notification_id = ?",
            (notification_id,)
        ).fetchone()

    assert saved is not None
    assert saved["patient_id"] == 1
    assert saved["message"] == "Appointment confirmed"


@pytest.mark.parametrize("payload", [
    {
        "appointment_id": -1,
        "patient_id": 1,
        "message": "Appointment confirmed"
    },
    {
        "appointment_id": 505,
        "patient_id": 0,
        "message": "Appointment confirmed"
    },
    {
        "appointment_id": 505,
        "patient_id": 1,
        "message": ""
    },
    {
        "appointment_id": "invalid",
        "patient_id": 1,
        "message": "Appointment confirmed"
    },
    {
        "appointment_id": 505,
        "patient_id": 1,
        "message": 123
    }
])
def test_create_notification_invalid_data(test_db, payload):
    client = app.test_client()

    response = client.post("/notifications", json=payload)

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "Invalid notification data"
    }

    # Invalid requests must not create database records.
    with test_db() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM notifications"
        ).fetchone()[0]

    assert count == 0


def test_failed_notification_can_be_retried(monkeypatch, test_db):
    import sns_client

    publish_calls = []

    def mock_publish(message):
        publish_calls.append(message)

        if len(publish_calls) == 1:
            raise RuntimeError("Simulated SNS failure")

        return "mock-sns-retry-123"

    monkeypatch.setattr(
        sns_client,
        "publish_notification",
        mock_publish
    )

    client = app.test_client()

    payload = {
        "appointment_id": 507,
        "patient_id": 1,
        "message": "Appointment confirmation"
    }

    first = client.post("/notifications", json=payload)

    assert first.status_code == 503
    assert first.get_json()["status"] == "failed"

    second = client.post("/notifications", json=payload)

    assert second.status_code == 200
    assert second.get_json()["status"] == "published"
    assert second.get_json()["sns_message_id"] == "mock-sns-retry-123"

    assert len(publish_calls) == 2

    with test_db() as connection:
        saved = connection.execute(
            "SELECT status, sns_message_id, error_description "
            "FROM notifications WHERE appointment_id = ?",
            (507,)
        ).fetchone()

    assert saved["status"] == "published"
    assert saved["sns_message_id"] == "mock-sns-retry-123"
    assert saved["error_description"] is None

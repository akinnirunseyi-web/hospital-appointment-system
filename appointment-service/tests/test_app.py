from types import SimpleNamespace

import pytest


@pytest.fixture
def service(tmp_path, monkeypatch):
    import database

    # Use a separate SQLite database for every test.
    monkeypatch.setattr(
        database,
        "DATABASE",
        tmp_path / "appointments_test.db"
    )

    import app as appointment_app

    database.init_db()

    return appointment_app


@pytest.fixture
def client(service):
    return service.app.test_client()


def mock_valid_patient(monkeypatch, service):
    response = SimpleNamespace(
        status_code=200,
        json=lambda: {"patient": {"id": 1}}
    )

    monkeypatch.setattr(
        service.requests,
        "get",
        lambda *args, **kwargs: response
    )


def mock_notification(monkeypatch, service, status_code=201):
    response = SimpleNamespace(status_code=status_code)

    monkeypatch.setattr(
        service.requests,
        "post",
        lambda *args, **kwargs: response
    )


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "healthy"}


def test_get_available_slots(client):
    response = client.get("/slots")

    assert response.status_code == 200

    slots = response.get_json()

    assert len(slots) == 5
    assert all(slot["status"] == "available" for slot in slots)

    assert set(slots[0].keys()) == {
        "slot_id",
        "doctor_id",
        "starts_at",
        "status"
    }


def test_get_appointments_empty(client):
    response = client.get("/appointments")

    assert response.status_code == 200
    assert response.get_json() == []


def test_create_appointment_success(
    client, service, monkeypatch
):
    mock_valid_patient(monkeypatch, service)
    mock_notification(monkeypatch, service)

    response = client.post(
        "/appointments",
        json={"patient_id": 1, "slot_id": 101}
    )

    assert response.status_code == 201

    appointment = response.get_json()

    assert appointment["patient_id"] == 1
    assert appointment["slot_id"] == 101
    assert appointment["doctor_id"] == 10
    assert appointment["status"] == "confirmed"
    assert appointment["notification_status"] == "published"

    appointments_response = client.get("/appointments")
    appointments = appointments_response.get_json()

    assert len(appointments) == 1
    assert appointments[0]["status"] == "confirmed"
    assert "created_at" in appointments[0]


def test_create_appointment_invalid_payload(client):
    response = client.post(
        "/appointments",
        json={"patient_id": "abc", "slot_id": 101}
    )

    assert response.status_code == 400


def test_create_appointment_patient_not_found(
    client, service, monkeypatch
):
    response_mock = SimpleNamespace(
        status_code=404,
        json=lambda: {}
    )

    monkeypatch.setattr(
        service.requests,
        "get",
        lambda *args, **kwargs: response_mock
    )

    response = client.post(
        "/appointments",
        json={"patient_id": 9999, "slot_id": 101}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Patient not found"


def test_duplicate_booking_rejected(
    client, service, monkeypatch
):
    mock_valid_patient(monkeypatch, service)
    mock_notification(monkeypatch, service)

    first_response = client.post(
        "/appointments",
        json={"patient_id": 1, "slot_id": 101}
    )

    second_response = client.post(
        "/appointments",
        json={"patient_id": 1, "slot_id": 101}
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_cancel_appointment_and_release_slot(
    client, service, monkeypatch
):
    mock_valid_patient(monkeypatch, service)
    mock_notification(monkeypatch, service)

    booking_response = client.post(
        "/appointments",
        json={"patient_id": 1, "slot_id": 101}
    )

    assert booking_response.status_code == 201

    appointment_id = booking_response.get_json()["appointment_id"]

    cancel_response = client.patch(
        f"/appointments/{appointment_id}/cancel"
    )

    assert cancel_response.status_code == 200
    assert cancel_response.get_json()["status"] == "cancelled"

    appointments = client.get("/appointments").get_json()

    assert appointments[0]["status"] == "cancelled"

    available_slots = client.get("/slots").get_json()

    assert any(slot["slot_id"] == 101 for slot in available_slots)


def test_cancel_already_cancelled_appointment(
    client, service, monkeypatch
):
    mock_valid_patient(monkeypatch, service)
    mock_notification(monkeypatch, service)

    booking_response = client.post(
        "/appointments",
        json={"patient_id": 1, "slot_id": 101}
    )

    appointment_id = booking_response.get_json()["appointment_id"]

    client.patch(f"/appointments/{appointment_id}/cancel")

    second_cancel = client.patch(
        f"/appointments/{appointment_id}/cancel"
    )

    assert second_cancel.status_code == 409


def test_notification_failure_does_not_cancel_booking(
    client, service, monkeypatch
):
    mock_valid_patient(monkeypatch, service)

    # Simulate an unavailable Notification Service.
    def failed_notification(*args, **kwargs):
        raise service.requests.ConnectionError(
            "Notification Service unavailable"
        )

    monkeypatch.setattr(
        service.requests,
        "post",
        failed_notification
    )

    response = client.post(
        "/appointments",
        json={"patient_id": 1, "slot_id": 102}
    )

    assert response.status_code == 201
    assert response.get_json()["status"] == "confirmed"
    assert response.get_json()["notification_status"] == "failed"

    appointments = client.get("/appointments").get_json()

    assert len(appointments) == 1
    assert appointments[0]["status"] == "confirmed"

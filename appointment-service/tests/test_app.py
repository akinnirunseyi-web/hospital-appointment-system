from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from threading import Barrier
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

    now = datetime.now(timezone.utc)
    future = (now + timedelta(days=1)).replace(
        hour=14, minute=0, second=0, microsecond=0
    )
    past = now - timedelta(days=1)
    slots = [
        (100, 10, past),
        (101, 10, future),
        (102, 10, future + timedelta(hours=1)),
        (103, 11, future),
        (104, 11, future + timedelta(hours=1)),
        (105, 12, future),
    ]

    with closing(database.get_connection()) as connection, connection:
        connection.execute("DELETE FROM slots")
        connection.executemany(
            "INSERT INTO slots (slot_id, doctor_id, starts_at) VALUES (?, ?, ?)",
            [
                (slot_id, doctor_id, starts_at.strftime("%Y-%m-%dT%H:%M:%SZ"))
                for slot_id, doctor_id, starts_at in slots
            ],
        )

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


def mock_notification(
    monkeypatch, service, status_code=201, body=None
):
    if body is None:
        body = (
            {"status": "published"}
            if 200 <= status_code < 300
            else {"status": "failed"}
        )

    response = SimpleNamespace(
        status_code=status_code,
        json=lambda: body
    )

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
        "status",
        "doctor_name",
    }
    assert any(slot["doctor_name"] == "Dr. Maya Chen" for slot in slots)
    assert all(slot["slot_id"] != 100 for slot in slots)


def test_get_appointments_empty(client):
    response = client.get("/appointments")

    assert response.status_code == 200
    assert response.get_json() == []


def test_create_appointment_success(
    client, service, monkeypatch
):
    mock_valid_patient(monkeypatch, service)
    monkeypatch.setattr(service, "ZoneInfo", lambda name: timezone(timedelta(hours=-5)))
    with closing(service.get_connection()) as connection, connection:
        connection.execute(
            "UPDATE slots SET starts_at = ? WHERE slot_id = 101",
            ("2099-12-03T16:00:00Z",),
        )

    notifications = []

    def publish(url, json, timeout):
        notifications.append(json)
        return SimpleNamespace(status_code=201, json=lambda: {"status": "published"})

    monkeypatch.setattr(service.requests, "post", publish)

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

    assert notifications == [{
        "appointment_id": appointment["appointment_id"],
        "patient_id": 1,
        "message": (
            "Your appointment with Dr. Maya Chen at Cedarbridge Hospital is confirmed for "
            "Thursday, December 3, 2099 at 11:00 AM Eastern time."
        ),
    }]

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

def test_create_appointment_slot_not_found(client, service, monkeypatch):
    mock_valid_patient(monkeypatch, service)

    response = client.post(
        "/appointments",
        json={"patient_id": 1, "slot_id": 9999}
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Appointment slot not found"

    appointments = client.get("/appointments").get_json()
    assert appointments == []


def test_different_patient_cannot_book_same_slot(client, service, monkeypatch):
    # Mock Patient Service to validate both patients.
    def mock_patient_response(url, **kwargs):
        patient_id = int(url.rstrip("/").split("/")[-1])
        return SimpleNamespace(
            status_code=200,
            json=lambda: {"patient": {"id": patient_id}}
        )

    monkeypatch.setattr(service.requests, "get", mock_patient_response)
    mock_notification(monkeypatch, service)

    # Patient 1 books slot 101.
    first_response = client.post(
        "/appointments",
        json={"patient_id": 1, "slot_id": 101}
    )

    # Patient 2 attempts to book the same slot.
    second_response = client.post(
        "/appointments",
        json={"patient_id": 2, "slot_id": 101}
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409

    # Verify only one appointment exists.
    appointments = client.get("/appointments").get_json()
    assert len(appointments) == 1
    assert appointments[0]["patient_id"] == 1


def test_patient_service_unavailable(client, service, monkeypatch):
    # Simulate a connection failure to Patient Service.
    def unavailable_patient_service(*args, **kwargs):
        raise service.requests.ConnectionError(
            "Patient Service unavailable"
        )

    monkeypatch.setattr(
        service.requests,
        "get",
        unavailable_patient_service
    )

    response = client.post(
        "/appointments",
        json={"patient_id": 1, "slot_id": 101}
    )

    # Booking must be rejected.
    assert response.status_code == 503
    assert "error" in response.get_json()

    # No appointment should have been created.
    appointments = client.get("/appointments").get_json()
    assert appointments == []

    # Slot 101 must still be available.
    slots = client.get("/slots").get_json()
    assert any(slot["slot_id"] == 101 for slot in slots)


def test_cancel_nonexistent_appointment(client):
    # Attempt to cancel an appointment that does not exist.
    response = client.patch("/appointments/9999/cancel")

    # Confirm the API returns HTTP 404.
    assert response.status_code == 404
    assert response.get_json()["error"] == "Appointment not found"

    # Confirm no appointments were created or modified.
    appointments = client.get("/appointments").get_json()
    assert appointments == []


def test_booked_slot_removed_from_available_slots(client, service, monkeypatch):
    # Mock a valid patient and successful notification.
    mock_valid_patient(monkeypatch, service)
    mock_notification(monkeypatch, service)

    # Verify slot 101 is initially available.
    slots_before = client.get("/slots").get_json()
    assert any(slot["slot_id"] == 101 for slot in slots_before)

    # Book slot 101.
    response = client.post(
        "/appointments",
        json={"patient_id": 1, "slot_id": 101}
    )

    assert response.status_code == 201

    # Verify slot 101 is no longer available.
    slots_after = client.get("/slots").get_json()
    assert not any(slot["slot_id"] == 101 for slot in slots_after)

    # Verify the appointment was saved.
    appointments = client.get("/appointments").get_json()
    assert len(appointments) == 1
    assert appointments[0]["slot_id"] == 101
    assert appointments[0]["status"] == "confirmed"


def test_invalid_patient_service_response(client, service, monkeypatch):
    # Simulate Patient Service returning incorrect patient information.
    invalid_response = SimpleNamespace(
        status_code=200,
        json=lambda: {"patient": {"id": 999}}
    )

    monkeypatch.setattr(
        service.requests,
        "get",
        lambda *args, **kwargs: invalid_response
    )

    # Attempt to book for patient 1.
    response = client.post(
        "/appointments",
        json={"patient_id": 1, "slot_id": 101}
    )

    # Booking must be rejected because the patient ID does not match.
    assert response.status_code == 503
    assert response.get_json()["error"] == "Invalid response from Patient Service"

    # Verify no appointment was created.
    appointments = client.get("/appointments").get_json()
    assert appointments == []

    # Verify the slot remains available.
    slots = client.get("/slots").get_json()
    assert any(slot["slot_id"] == 101 for slot in slots)


def test_notification_http_503_does_not_cancel_booking(
    client, service, monkeypatch
):
    # Mock successful patient validation.
    mock_valid_patient(monkeypatch, service)

    # Simulate Notification Service responding with HTTP 503.
    mock_notification(monkeypatch, service, status_code=503)

    # Create an appointment.
    response = client.post(
        "/appointments",
        json={"patient_id": 1, "slot_id": 101}
    )

    # Appointment should still be confirmed.
    assert response.status_code == 201
    assert response.get_json()["status"] == "confirmed"

    # Notification failure should be reported.
    assert response.get_json()["notification_status"] == "failed"

    # Verify the appointment remains saved.
    appointments = client.get("/appointments").get_json()
    assert len(appointments) == 1
    assert appointments[0]["status"] == "confirmed"

    # Verify the booked slot is no longer available.
    slots = client.get("/slots").get_json()
    assert not any(slot["slot_id"] == 101 for slot in slots)


def test_notification_http_200_failed_body_reports_failure(
    client, service, monkeypatch
):
    mock_valid_patient(monkeypatch, service)

    mock_notification(
        monkeypatch,
        service,
        status_code=200,
        body={"status": "failed"}
    )

    response = client.post(
        "/appointments",
        json={"patient_id": 1, "slot_id": 101}
    )

    assert response.status_code == 201

    result = response.get_json()
    assert result["status"] == "confirmed"
    assert result["notification_status"] == "failed"

    appointments = client.get("/appointments").get_json()

    assert len(appointments) == 1
    assert appointments[0]["status"] == "confirmed"


def test_simultaneous_bookings_confirm_only_one_patient(service, monkeypatch):
    both_requests_ready = Barrier(2)
    mock_notification(monkeypatch, service)

    def validate_patient(url, timeout):
        patient_id = int(url.rsplit("/", 1)[-1])
        both_requests_ready.wait(timeout=10)
        return SimpleNamespace(
            status_code=200,
            json=lambda: {"patient": {"id": patient_id}},
        )

    monkeypatch.setattr(service.requests, "get", validate_patient)

    def book_slot(patient_id):
        with service.app.test_client() as client:
            response = client.post(
                "/appointments",
                json={"patient_id": patient_id, "slot_id": 101},
            )
            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        status_codes = list(executor.map(book_slot, (1, 2)))

    assert sorted(status_codes) == [201, 409]

    with service.app.test_client() as client:
        appointments = client.get("/appointments").get_json()
        available_ids = {slot["slot_id"] for slot in client.get("/slots").get_json()}

    assert len(appointments) == 1
    assert appointments[0]["slot_id"] == 101
    assert appointments[0]["status"] == "confirmed"
    assert 101 not in available_ids
    assert 103 in available_ids


def test_booking_returning_patient_validates_details(client, service, monkeypatch):
    def post(url, json, timeout):
        assert url == f"{service.PATIENT_SERVICE_URL}/patients/verify-details"
        assert json == {"email": "morgan.ellis@example.com", "phone": "519-555-0101"}
        assert timeout == 5
        return SimpleNamespace(
            status_code=200,
            json=lambda: {"patient": {"id": 18, "name": "Morgan Ellis"}},
        )

    monkeypatch.setattr(service.requests, "post", post)

    response = client.post("/booking/returning-patient", json={
        "email": "morgan.ellis@example.com", "phone": "519-555-0101",
    })
    assert response.status_code == 200
    assert response.get_json() == {"patient": {"id": 18, "name": "Morgan Ellis"}}
    assert client.get("/booking/demo-patients").status_code == 404


def test_booking_returning_patient_rejects_nonmatching_details(client, service, monkeypatch):
    monkeypatch.setattr(
        service.requests, "post", lambda *args, **kwargs: SimpleNamespace(status_code=404)
    )

    response = client.post("/booking/returning-patient", json={
        "email": "morgan.ellis@example.com", "phone": "519-555-0199",
    })
    assert response.status_code == 404
    assert "patient" not in response.get_json()


def test_patient_booking_confirmation_keeps_appointment_id_internal(client, service, monkeypatch):
    mock_valid_patient(monkeypatch, service)
    mock_notification(monkeypatch, service)

    response = client.post("/booking/appointments", json={"patient_id": 1, "slot_id": 101})

    assert response.status_code == 201
    assert response.get_json() == {"status": "confirmed"}
    appointments = client.get("/appointments").get_json()
    assert len(appointments) == 1
    assert appointments[0]["appointment_id"] > 0

    conflict = client.post("/booking/appointments", json={"patient_id": 1, "slot_id": 101})
    assert conflict.status_code == 409
    assert conflict.get_json()["error"] == "Appointment slot is already booked"

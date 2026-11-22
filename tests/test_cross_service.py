import uuid

import pytest
import requests


PATIENT_URL = "http://localhost:15001"
APPOINTMENT_URL = "http://localhost:15002"


def test_patient_registration_and_appointment_booking():
    unique_email = f"integration-{uuid.uuid4().hex}@example.com"

    patient_response = requests.post(
        f"{PATIENT_URL}/patients",
        json={
            "name": "Integration Test Patient",
            "email": unique_email,
            "phone": "555-0100",
        },
        timeout=10,
    )

    assert patient_response.status_code == 201
    patient_id = patient_response.json()["patient"]["id"]

    slots_response = requests.get(
        f"{APPOINTMENT_URL}/slots", timeout=10
    )
    assert slots_response.status_code == 200
    slots = slots_response.json()
    assert slots, "No available appointment slots"

    slot_id = slots[0]["slot_id"]
    appointment_id = None

    try:
        booking_response = requests.post(
            f"{APPOINTMENT_URL}/appointments",
            json={"patient_id": patient_id, "slot_id": slot_id},
            timeout=15,
        )

        assert booking_response.status_code == 201
        appointment = booking_response.json()
        appointment_id = appointment["appointment_id"]

        assert appointment["patient_id"] == patient_id
        assert appointment["slot_id"] == slot_id
        assert appointment["status"] == "confirmed"
        assert appointment["notification_status"] in ("published", "failed")

        saved_response = requests.get(
            f"{APPOINTMENT_URL}/appointments", timeout=10
        )
        assert saved_response.status_code == 200

        assert any(
            item["appointment_id"] == appointment_id
            and item["patient_id"] == patient_id
            and item["status"] == "confirmed"
            for item in saved_response.json()
        )

    finally:
        if appointment_id is not None:
            cancel_response = requests.patch(
                f"{APPOINTMENT_URL}/appointments/{appointment_id}/cancel",
                timeout=10,
            )
            assert cancel_response.status_code == 200



def test_duplicate_appointment_booking_is_rejected():
    # Register a unique patient for this test.
    patient_response = requests.post(
        f"{PATIENT_URL}/patients",
        json={
            "name": "Duplicate Booking Test Patient",
            "email": f"duplicate-{uuid.uuid4().hex}@example.com",
            "phone": "555-0103",
        },
        timeout=10,
    )
    assert patient_response.status_code == 201
    patient_id = patient_response.json()["patient"]["id"]

    # Find an available appointment slot.
    slots_response = requests.get(
        f"{APPOINTMENT_URL}/slots", timeout=10
    )
    assert slots_response.status_code == 200
    slots = slots_response.json()
    assert slots, "No available appointment slots"

    slot_id = slots[0]["slot_id"]
    appointment_id = None

    try:
        # First booking should succeed.
        first_response = requests.post(
            f"{APPOINTMENT_URL}/appointments",
            json={"patient_id": patient_id, "slot_id": slot_id},
            timeout=15,
        )
        assert first_response.status_code == 201
        appointment_id = first_response.json()["appointment_id"]

        # Second booking for the same slot must fail.
        duplicate_response = requests.post(
            f"{APPOINTMENT_URL}/appointments",
            json={"patient_id": patient_id, "slot_id": slot_id},
            timeout=15,
        )
        assert duplicate_response.status_code == 409
        assert (
            duplicate_response.json()["error"]
            == "Appointment slot is already booked"
        )

        # Verify there is only one confirmed booking for the slot.
        appointments_response = requests.get(
            f"{APPOINTMENT_URL}/appointments", timeout=10
        )
        assert appointments_response.status_code == 200

        matching = [
            item for item in appointments_response.json()
            if item["slot_id"] == slot_id
            and item["status"] == "confirmed"
        ]
        assert len(matching) == 1
        assert matching[0]["appointment_id"] == appointment_id

    finally:
        # Release the slot for future test runs.
        if appointment_id is not None:
            cancel_response = requests.patch(
                f"{APPOINTMENT_URL}/appointments/"
                f"{appointment_id}/cancel",
                timeout=10,
            )
            assert cancel_response.status_code == 200


def test_nonexistent_patient_booking_is_rejected():
    before_response = requests.get(
        f"{APPOINTMENT_URL}/appointments",
        timeout=10,
    )
    assert before_response.status_code == 200
    before_ids = {
        item["appointment_id"]
        for item in before_response.json()
    }

    patient_response = requests.get(
        f"{PATIENT_URL}/patients",
        timeout=10,
    )
    assert patient_response.status_code == 200

    existing_patient_ids = {
        item["id"]
        for item in patient_response.json()
    }

    nonexistent_patient_id = max(existing_patient_ids, default=0) + 1000000

    slots_response = requests.get(
        f"{APPOINTMENT_URL}/slots",
        timeout=10,
    )
    assert slots_response.status_code == 200
    available_slots = slots_response.json()
    assert available_slots, "No available slots for this test"

    response = requests.post(
        f"{APPOINTMENT_URL}/appointments",
        json={
            "patient_id": nonexistent_patient_id,
            "slot_id": available_slots[0]["slot_id"],
        },
        timeout=15,
    )

    assert response.status_code == 404
    assert response.json()["error"] == "Patient not found"

    after_response = requests.get(
        f"{APPOINTMENT_URL}/appointments",
        timeout=10,
    )
    assert after_response.status_code == 200

    after_ids = {
        item["appointment_id"]
        for item in after_response.json()
    }

    assert after_ids == before_ids

def test_appointment_has_notification_record():
    patient_response = requests.post(
        f"{PATIENT_URL}/patients",
        json={
            "name": "Notification Integration Patient",
            "email": f"notification-{uuid.uuid4().hex}@example.com",
            "phone": "555-0102",
        },
        timeout=10,
    )
    assert patient_response.status_code == 201
    patient_id = patient_response.json()["patient"]["id"]

    slots_response = requests.get(
        f"{APPOINTMENT_URL}/slots", timeout=10
    )
    assert slots_response.status_code == 200
    slots = slots_response.json()
    assert slots, "No available appointment slots"

    appointment_id = None

    try:
        booking_response = requests.post(
            f"{APPOINTMENT_URL}/appointments",
            json={
                "patient_id": patient_id,
                "slot_id": slots[0]["slot_id"],
            },
            timeout=15,
        )
        assert booking_response.status_code == 201

        appointment_id = booking_response.json()["appointment_id"]

        notifications_response = requests.get(
            "http://localhost:15003/notifications",
            timeout=10,
        )
        assert notifications_response.status_code == 200

        matching = [
            item for item in notifications_response.json()
            if item["appointment_id"] == appointment_id
        ]

        assert len(matching) == 1
        assert matching[0]["status"] in ("published", "failed")
        assert isinstance(matching[0]["notification_id"], int)

    finally:
        if appointment_id is not None:
            cancel_response = requests.patch(
                f"{APPOINTMENT_URL}/appointments/"
                f"{appointment_id}/cancel",
                timeout=10,
            )
            assert cancel_response.status_code == 200


def test_patient_service_outage():
    import subprocess
    import time

    compose = [
        "docker", "compose",
        "-p", "hospital-integration-test",
        "-f", "docker-compose.yml",
        "-f", "docker-compose.test.yml",
    ]

    before = requests.get(
        f"{APPOINTMENT_URL}/appointments", timeout=10
    )
    assert before.status_code == 200
    before_ids = {
        a["appointment_id"] for a in before.json()
    }

    slots = requests.get(
        f"{APPOINTMENT_URL}/slots", timeout=10
    ).json()
    assert slots, "No available appointment slots"

    try:
        subprocess.run(
            compose + ["stop", "patient-service"],
            check=True,
        )

        response = requests.post(
            f"{APPOINTMENT_URL}/appointments",
            json={"patient_id": 1, "slot_id": slots[0]["slot_id"]},
            timeout=15,
        )

        assert response.status_code == 503

        after = requests.get(
            f"{APPOINTMENT_URL}/appointments", timeout=10
        )
        assert after.status_code == 200
        assert {
            a["appointment_id"] for a in after.json()
        } == before_ids

    finally:
        subprocess.run(
            compose + ["start", "patient-service"],
            check=True,
        )

        for attempt in range(30):
            try:
                health = requests.get(
                    f"{PATIENT_URL}/health", timeout=2
                )
                if health.status_code == 200:
                    break
            except requests.RequestException:
                pass
            time.sleep(1)
        else:
            pytest.fail("Patient Service did not recover")

def test_notification_service_outage():
    import subprocess
    import time

    compose = [
        "docker", "compose",
        "-p", "hospital-integration-test",
        "-f", "docker-compose.yml",
        "-f", "docker-compose.test.yml",
    ]

    patient_response = requests.post(
        f"{PATIENT_URL}/patients",
        json={
            "name": "Notification Outage Patient",
            "email": f"outage-{uuid.uuid4().hex}@example.com",
            "phone": "555-0101",
        },
        timeout=10,
    )
    assert patient_response.status_code == 201
    patient_id = patient_response.json()["patient"]["id"]

    slots_response = requests.get(
        f"{APPOINTMENT_URL}/slots", timeout=10
    )
    assert slots_response.status_code == 200
    slots = slots_response.json()
    assert slots, "No available appointment slots"

    slot_id = slots[0]["slot_id"]

    try:
        subprocess.run(
            compose + ["stop", "notification-service"],
            check=True,
        )

        response = requests.post(
            f"{APPOINTMENT_URL}/appointments",
            json={"patient_id": patient_id, "slot_id": slot_id},
            timeout=15,
        )

        assert response.status_code == 201
        result = response.json()
        assert result["status"] == "confirmed"
        assert result["notification_status"] == "failed"

        appointments_response = requests.get(
            f"{APPOINTMENT_URL}/appointments", timeout=10
        )
        assert appointments_response.status_code == 200

        assert any(
            item["appointment_id"] == result["appointment_id"]
            and item["status"] == "confirmed"
            for item in appointments_response.json()
        )

    finally:
        subprocess.run(
            compose + ["start", "notification-service"],
            check=True,
        )

        for attempt in range(30):
            try:
                health = requests.get(
                    "http://localhost:15003/health", timeout=2
                )
                if health.status_code == 200:
                    break
            except requests.RequestException:
                pass
            time.sleep(1)
        else:
            pytest.fail("Notification Service did not recover")

        if "result" in locals() and "appointment_id" in result:
            cancel_response = requests.patch(
                f"{APPOINTMENT_URL}/appointments/"
                f"{result['appointment_id']}/cancel",
                timeout=10,
            )
            assert cancel_response.status_code == 200

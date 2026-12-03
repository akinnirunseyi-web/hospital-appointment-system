import os
import sqlite3
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests
from flask import Flask, jsonify, render_template, request

from database import DEMO_DOCTORS, get_connection, init_db
from observability import configure_observability


HOSPITAL_NAME = "Cedarbridge Hospital"


app = Flask(__name__)
init_db()
configure_observability(app, "appointment-service")

PATIENT_SERVICE_URL = os.getenv(
    "PATIENT_SERVICE_URL",
    "http://localhost:5001",
).rstrip("/")

NOTIFICATION_SERVICE_URL = os.getenv(
    "NOTIFICATION_SERVICE_URL",
    "http://localhost:5003",
).rstrip("/")


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "service": "Appointment Service",
        "status": "running",
    }), 200


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy"}), 200


@app.route("/booking", methods=["GET"])
def booking_page():
    return render_template("booking.html", hospital_name=HOSPITAL_NAME)


@app.route("/booking/returning-patient", methods=["POST"])
def find_booking_patient():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A valid JSON object is required."}), 400

    email = data.get("email")
    phone = data.get("phone")
    if not all(isinstance(value, str) and value.strip() for value in (email, phone)):
        return jsonify({"error": "Enter the email and phone number used to register."}), 400

    unavailable = {"error": "Patient lookup is temporarily unavailable."}
    try:
        response = requests.post(
            f"{PATIENT_SERVICE_URL}/patients/verify-details",
            json={"email": email, "phone": phone},
            timeout=5,
        )
        if response.status_code == 404:
            return jsonify({
                "error": "The email and phone number did not match a patient record."
            }), 404
        if response.status_code == 400:
            return jsonify({"error": "Enter a valid email and phone number."}), 400
        if response.status_code != 200:
            return jsonify(unavailable), 503
        payload = response.json()
    except ValueError:
        return jsonify({"error": "Patient Service returned an invalid response."}), 502
    except requests.RequestException:
        return jsonify(unavailable), 503

    patient = payload.get("patient") if isinstance(payload, dict) else None
    if (
        not isinstance(patient, dict)
        or type(patient.get("id")) is not int
        or patient["id"] <= 0
        or not isinstance(patient.get("name"), str)
        or not patient["name"].strip()
    ):
        return jsonify({"error": "Patient Service returned an invalid response."}), 502

    return jsonify({"patient": {"id": patient["id"], "name": patient["name"]}}), 200


@app.route("/booking/patients", methods=["POST"])
def register_booking_patient():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "A valid JSON object is required"}), 400

    try:
        response = requests.post(
            f"{PATIENT_SERVICE_URL}/patients",
            json={
                "name": data.get("name"),
                "email": data.get("email"),
                "phone": data.get("phone"),
            },
            timeout=5,
        )

        if response.status_code not in (201, 400, 409):
            return jsonify({
                "error": "Patient registration is temporarily unavailable"
            }), 503

        payload = response.json()

    except (requests.RequestException, ValueError):
        return jsonify({
            "error": "Patient registration is temporarily unavailable"
        }), 503

    if response.status_code == 400:
        return jsonify({"error": "Name, email, and phone are required"}), 400

    if response.status_code == 409:
        return jsonify({
            "error": "This email is already registered. Use the returning patient form."
        }), 409

    patient = payload.get("patient") if isinstance(payload, dict) else None
    if (
        not isinstance(patient, dict)
        or type(patient.get("id")) is not int
        or patient["id"] <= 0
        or not isinstance(patient.get("name"), str)
        or not patient["name"].strip()
    ):
        return jsonify({
            "error": "Patient Service returned an invalid registration response"
        }), 502

    return jsonify({
        "patient": {
            "id": patient["id"],
            "name": patient["name"],
        }
    }), 201


@app.route("/slots", methods=["GET"])
def get_slots():
    connection = get_connection()

    try:
        slots = connection.execute("""
            SELECT slot_id, doctor_id, starts_at, status
            FROM slots
            WHERE status = 'available'
              AND julianday(starts_at) > julianday('now')
            ORDER BY starts_at
        """).fetchall()

        available_slots = []
        for slot in slots:
            slot_data = dict(slot)
            slot_data["doctor_name"] = DEMO_DOCTORS.get(
                slot["doctor_id"], "Doctor name unavailable"
            )
            available_slots.append(slot_data)

        return jsonify(available_slots), 200

    finally:
        connection.close()


@app.route("/appointments", methods=["GET"])
def get_appointments():
    connection = get_connection()

    try:
        appointments = connection.execute("""
            SELECT appointment_id, patient_id, slot_id,
                   doctor_id, status, created_at
            FROM appointments
            ORDER BY appointment_id
        """).fetchall()

        return jsonify([
            dict(appointment) for appointment in appointments
        ]), 200

    finally:
        connection.close()


def appointment_confirmation_message(doctor_id, starts_at):
    doctor = DEMO_DOCTORS.get(doctor_id)
    confirmation = (
        f"Your appointment with {doctor} at {HOSPITAL_NAME}"
        if doctor else f"Your appointment at {HOSPITAL_NAME}"
    )

    try:
        start = datetime.fromisoformat(starts_at)
    except ValueError:
        return f"{confirmation} is confirmed."

    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)

    try:
        start = start.astimezone(ZoneInfo("America/Toronto"))
        time_zone = "Eastern time"
    except ZoneInfoNotFoundError:
        start = start.astimezone(timezone.utc)
        time_zone = "UTC"

    date = f"{start:%A, %B} {start.day}, {start.year}"
    time = start.strftime("%I:%M %p").lstrip("0")
    return f"{confirmation} is confirmed for {date} at {time} {time_zone}."


@app.route("/appointments", methods=["POST"])
def create_appointment():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "A valid JSON object is required"
        }), 400

    patient_id = data.get("patient_id")
    slot_id = data.get("slot_id")

    if (
        isinstance(patient_id, bool)
        or not isinstance(patient_id, int)
        or patient_id <= 0
        or isinstance(slot_id, bool)
        or not isinstance(slot_id, int)
        or slot_id <= 0
    ):
        return jsonify({
            "error": "Valid positive integer patient_id and slot_id are required"
        }), 400

    # Validate the patient through the Patient Service.
    try:
        patient_response = requests.get(
            f"{PATIENT_SERVICE_URL}/patients/{patient_id}",
            timeout=5,
        )

        if patient_response.status_code == 404:
            return jsonify({"error": "Patient not found"}), 404

        if patient_response.status_code != 200:
            return jsonify({"error": "Patient Service is unavailable"}), 503

        patient_data = patient_response.json()

        if (
            not isinstance(patient_data, dict)
            or not isinstance(patient_data.get("patient"), dict)
            or patient_data["patient"].get("id") != patient_id
        ):
            return jsonify({
                "error": "Invalid response from Patient Service"
            }), 503

    except (requests.RequestException, ValueError):
        return jsonify({
            "error": "Unable to validate patient with Patient Service"
        }), 503

    # Verify and reserve the slot in one transaction.
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        slot = connection.execute("""
            SELECT slot_id, doctor_id, starts_at, status
            FROM slots
            WHERE slot_id = ?
        """, (slot_id,)).fetchone()

        if slot is None:
            connection.rollback()
            return jsonify({"error": "Appointment slot not found"}), 404

        if slot["status"] != "available":
            connection.rollback()
            return jsonify({
                "error": "Appointment slot is already booked"
            }), 409

        cursor = connection.execute("""
            UPDATE slots
            SET status = 'booked'
            WHERE slot_id = ? AND status = 'available'
              AND julianday(starts_at) > julianday('now')
        """, (slot_id,))

        if cursor.rowcount != 1:
            connection.rollback()
            return jsonify({
                "error": "Appointment slot is no longer available"
            }), 409

        created_at = datetime.now(
            timezone.utc
        ).isoformat().replace("+00:00", "Z")

        cursor = connection.execute("""
            INSERT INTO appointments
                (patient_id, slot_id, doctor_id, status, created_at)
            VALUES (?, ?, ?, 'confirmed', ?)
        """, (
            patient_id,
            slot_id,
            slot["doctor_id"],
            created_at,
        ))

        appointment_id = cursor.lastrowid
        connection.commit()

    except sqlite3.IntegrityError:
        connection.rollback()
        return jsonify({
            "error": "This slot already has a confirmed appointment"
        }), 409

    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Database error during appointment creation")
        return jsonify({"error": "Unable to create appointment"}), 500

    finally:
        connection.close()

    # Send the notification after the booking is committed.
    notification_status = "failed"

    try:
        notification_response = requests.post(
            f"{NOTIFICATION_SERVICE_URL}/notifications",
            json={
                "appointment_id": appointment_id,
                "patient_id": patient_id,
                "message": appointment_confirmation_message(
                    slot["doctor_id"], slot["starts_at"]
                ),
            },
            timeout=5,
        )

        if 200 <= notification_response.status_code < 300:
            try:
                notification_data = notification_response.json()
            except (ValueError, AttributeError):
                notification_data = {}

            if (
                isinstance(notification_data, dict)
                and notification_data.get("status") == "published"
            ):
                notification_status = "published"

    except requests.RequestException:
        app.logger.warning("Notification delivery failed")

    return jsonify({
        "appointment_id": appointment_id,
        "patient_id": patient_id,
        "slot_id": slot_id,
        "doctor_id": slot["doctor_id"],
        "status": "confirmed",
        "notification_status": notification_status,
    }), 201


@app.route("/booking/appointments", methods=["POST"])
def create_patient_booking():
    response, status = create_appointment()
    if status == 201:
        return jsonify({"status": "confirmed"}), status
    return response, status


@app.route("/appointments/<int:appointment_id>/cancel", methods=["PATCH"])
def cancel_appointment(appointment_id):
    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        appointment = connection.execute("""
            SELECT appointment_id, slot_id, status
            FROM appointments
            WHERE appointment_id = ?
        """, (appointment_id,)).fetchone()

        if appointment is None:
            connection.rollback()
            return jsonify({"error": "Appointment not found"}), 404

        if appointment["status"] == "cancelled":
            connection.rollback()
            return jsonify({"error": "Appointment is already cancelled"}), 409

        connection.execute("""
            UPDATE appointments
            SET status = 'cancelled'
            WHERE appointment_id = ?
        """, (appointment_id,))

        connection.execute("""
            UPDATE slots
            SET status = 'available'
            WHERE slot_id = ?
        """, (appointment["slot_id"],))

        connection.commit()

        return jsonify({
            "appointment_id": appointment_id,
            "status": "cancelled",
            "slot_id": appointment["slot_id"],
        }), 200

    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Database error during cancellation")
        return jsonify({"error": "Unable to cancel appointment"}), 500

    finally:
        connection.close()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002, debug=False)
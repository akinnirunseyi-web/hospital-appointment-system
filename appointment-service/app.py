import os
import sqlite3
from datetime import datetime, timezone

import requests
from flask import Flask, jsonify, request

from database import get_connection, init_db
from observability import configure_observability


app = Flask(__name__)
init_db()
configure_observability(app, 'appointment-service')

PATIENT_SERVICE_URL = os.getenv(
    "PATIENT_SERVICE_URL",
    "http://localhost:5001"
).rstrip("/")

NOTIFICATION_SERVICE_URL = os.getenv(
    "NOTIFICATION_SERVICE_URL",
    "http://localhost:5003"
).rstrip("/")


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "service": "Appointment Service",
        "status": "running"
    }), 200


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy"}), 200


@app.route("/slots", methods=["GET"])
def get_slots():
    connection = get_connection()

    try:
        slots = connection.execute("""
            SELECT slot_id, doctor_id, starts_at, status
            FROM slots
            WHERE status = 'available'
            ORDER BY starts_at
        """).fetchall()

        return jsonify([dict(slot) for slot in slots]), 200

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

    # Step 1: Validate the patient through Patient Service.
    try:
        patient_response = requests.get(
            f"{PATIENT_SERVICE_URL}/patients/{patient_id}",
            timeout=5
        )

        if patient_response.status_code == 404:
            return jsonify({
                "error": "Patient not found"
            }), 404

        if patient_response.status_code != 200:
            return jsonify({
                "error": "Patient Service is unavailable"
            }), 503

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

    # Step 2: Atomically verify and reserve the slot.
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
            return jsonify({
                "error": "Appointment slot not found"
            }), 404

        if slot["status"] != "available":
            connection.rollback()
            return jsonify({
                "error": "Appointment slot is already booked"
            }), 409

        cursor = connection.execute("""
            UPDATE slots
            SET status = 'booked'
            WHERE slot_id = ? AND status = 'available'
        """, (slot_id,))

        if cursor.rowcount != 1:
            connection.rollback()
            return jsonify({
                "error": "Appointment slot is already booked"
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
            created_at
        ))

        appointment_id = cursor.lastrowid

        # Commit before attempting notification.
        connection.commit()

    except sqlite3.IntegrityError:
        connection.rollback()
        return jsonify({
            "error": "This slot already has a confirmed appointment"
        }), 409

    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Database error during appointment creation")
        return jsonify({
            "error": "Unable to create appointment"
        }), 500

    finally:
        connection.close()

    # Step 3: Send notification AFTER the appointment is committed.
    notification_status = "failed"

    try:
        notification_response = requests.post(
            f"{NOTIFICATION_SERVICE_URL}/notifications",
            json={
                "appointment_id": appointment_id,
                "patient_id": patient_id,
                "message": (
                    f"Your appointment {appointment_id} "
                    f"has been confirmed for {slot['starts_at']}."
                )
            },
            timeout=5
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
        app.logger.warning(
            "Notification delivery failed"
        )

    # Step 4: Return the confirmed appointment.
    return jsonify({
        "appointment_id": appointment_id,
        "patient_id": patient_id,
        "slot_id": slot_id,
        "doctor_id": slot["doctor_id"],
        "status": "confirmed",
        "notification_status": notification_status
    }), 201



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
            return jsonify({
                "error": "Appointment not found"
            }), 404

        if appointment["status"] == "cancelled":
            connection.rollback()
            return jsonify({
                "error": "Appointment is already cancelled"
            }), 409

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
            "slot_id": appointment["slot_id"]
        }), 200

    except sqlite3.Error:
        connection.rollback()
        app.logger.exception("Database error during cancellation")
        return jsonify({
            "error": "Unable to cancel appointment"
        }), 500

    finally:
        connection.close()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002, debug=False)

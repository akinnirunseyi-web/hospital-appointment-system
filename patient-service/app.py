
from flask import Flask, jsonify, request
from database import get_connection, init_db
from observability import configure_observability
import sqlite3

app = Flask(__name__)
init_db()
configure_observability(app, 'patient-service')

@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "service": "Patient Service",
        "status": "running",
        "message": "Welcome to the Hospital Appointment System"
    })

@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "healthy"
    })


@app.route("/patients", methods=["POST"])
def register_patient():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "A valid JSON object is required"
        }), 400

    name = data.get("name")
    email = data.get("email")
    phone = data.get("phone")

    if not all(isinstance(value, str) and value.strip()
               for value in [name, email, phone]):
        return jsonify({
            "error": "Name, email and phone are required"
        }), 400

    name = name.strip()
    email = email.strip().lower()
    phone = phone.strip()

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO patients (name, email, phone)
            VALUES (?, ?, ?)
            """,
            (name, email, phone)
        )

        connection.commit()

        return jsonify({
            "message": "Patient registered successfully",
            "patient": {
                "id": cursor.lastrowid,
                "name": name,
                "email": email,
                "phone": phone
            }
        }), 201

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "A patient with this email already exists"
        }), 409

    finally:
        connection.close()


@app.route("/patients", methods=["GET"])
def get_patients():
    connection = get_connection()

    try:
        patients = connection.execute(
            """
            SELECT id, name, email, phone
            FROM patients
            ORDER BY id
            """
        ).fetchall()

        return jsonify([
            dict(patient) for patient in patients
        ]), 200

    finally:
        connection.close()



@app.route("/patients/verify-details", methods=["POST"])
def verify_patient_details():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A valid JSON object is required."}), 400

    email = data.get("email")
    phone = data.get("phone")
    if not all(isinstance(value, str) and value.strip() for value in (email, phone)):
        return jsonify({"error": "Enter the email and phone number used to register."}), 400

    # Ignore common formatting characters so, for example, spaces and dashes
    # do not prevent the same number from matching.
    formatting = str.maketrans("", "", " +().-")
    phone_digits = phone.strip().translate(formatting)
    if not phone_digits.isascii() or not phone_digits.isdecimal():
        return jsonify({"error": "Enter a valid phone number."}), 400

    connection = get_connection()
    try:
        patient = connection.execute(
            "SELECT id, name, phone FROM patients WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()
    finally:
        connection.close()

    if patient is None or patient["phone"].strip().translate(formatting) != phone_digits:
        return jsonify({"error": "The email and phone number did not match a patient record."}), 404

    return jsonify({"patient": {"id": patient["id"], "name": patient["name"]}}), 200


@app.route("/patients/<int:patient_id>", methods=["GET"])
def get_patient(patient_id):
    connection = get_connection()

    try:
        patient = connection.execute(
            """
            SELECT id, name, email, phone
            FROM patients
            WHERE id = ?
            """,
            (patient_id,)
        ).fetchone()

        if patient is None:
            return jsonify({
                "error": "Patient not found"
            }), 404

        return jsonify({
            "patient": dict(patient)
        }), 200

    finally:
        connection.close()

@app.route("/patients/<int:patient_id>", methods=["PUT"])
def update_patient(patient_id):
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "A valid JSON object is required"
        }), 400

    name = data.get("name")
    email = data.get("email")
    phone = data.get("phone")

    if not all(isinstance(value, str) and value.strip()
               for value in [name, email, phone]):
        return jsonify({
            "error": "Name, email and phone are required"
        }), 400

    name = name.strip()
    email = email.strip().lower()
    phone = phone.strip()

    connection = get_connection()

    try:
        existing = connection.execute(
            "SELECT id FROM patients WHERE id = ?",
            (patient_id,)
        ).fetchone()

        if existing is None:
            return jsonify({
                "error": "Patient not found"
            }), 404

        connection.execute(
            """
            UPDATE patients
            SET name = ?, email = ?, phone = ?
            WHERE id = ?
            """,
            (name, email, phone, patient_id)
        )
        connection.commit()

        return jsonify({
            "message": "Patient updated successfully",
            "patient": {
                "id": patient_id,
                "name": name,
                "email": email,
                "phone": phone
            }
        }), 200

    except sqlite3.IntegrityError:
        return jsonify({
            "error": "A patient with this email already exists"
        }), 409

    finally:
        connection.close()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=True)

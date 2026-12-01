from flask import Flask, jsonify
from database import get_connection, init_db
from observability import configure_observability

app = Flask(__name__)
init_db()
configure_observability(app, 'notification-service')


@app.get("/health")
def health():
    return jsonify({"status": "healthy"}), 200


@app.get("/notifications")
def list_notifications():
    with get_connection() as connection:
        records = connection.execute("""
            SELECT notification_id, appointment_id,
                   status, sns_message_id
            FROM notifications
            ORDER BY notification_id
        """).fetchall()

    return jsonify([dict(record) for record in records]), 200




@app.get("/notifications/<int:notification_id>")
def get_notification(notification_id):
    with get_connection() as connection:
        record = connection.execute("""
            SELECT notification_id, appointment_id,
                   status, sns_message_id
            FROM notifications
            WHERE notification_id = ?
        """, (notification_id,)).fetchone()

    if record is None:
        return jsonify({"error": "Notification not found"}), 404

    return jsonify(dict(record)), 200



@app.post("/notifications")
def create_notification():
    from flask import request
    from sns_client import publish_notification

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON body"}), 400

    required = ("appointment_id", "patient_id", "message")
    if any(field not in data for field in required):
        return jsonify({"error": "Missing required fields"}), 400

    appointment_id = data["appointment_id"]
    patient_id = data["patient_id"]
    message = data["message"]

    if (type(appointment_id) is not int or appointment_id <= 0
            or type(patient_id) is not int or patient_id <= 0
            or not isinstance(message, str) or not message.strip()):
        return jsonify({"error": "Invalid notification data"}), 400

    is_retry = False

    with get_connection() as connection:
        existing = connection.execute(
            """SELECT notification_id, appointment_id, patient_id,
                      message, status, sns_message_id
               FROM notifications
               WHERE appointment_id = ?""",
            (appointment_id,)
        ).fetchone()

        if existing:
            if existing["status"] == "published":
                return jsonify({
                    "notification_id": existing["notification_id"],
                    "appointment_id": existing["appointment_id"],
                    "status": "published",
                    "sns_message_id": existing["sns_message_id"]
                }), 200

            notification_id = existing["notification_id"]
            message = existing["message"]
            is_retry = True

        else:
            cursor = connection.execute(
                """INSERT INTO notifications
                   (appointment_id, patient_id, message, status)
                   VALUES (?, ?, ?, 'failed')""",
                (appointment_id, patient_id, message)
            )
            notification_id = cursor.lastrowid

    try:
        sns_message_id = publish_notification(message)

    except Exception:
        app.logger.exception("SNS notification publication failed")
        with get_connection() as connection:
            connection.execute(
                """UPDATE notifications
                   SET status = 'failed',
                       sns_message_id = NULL,
                       error_description = ?
                   WHERE notification_id = ?""",
                ("SNS publication failed", notification_id)
            )

        return jsonify({
            "notification_id": notification_id,
            "appointment_id": appointment_id,
            "status": "failed",
            "error": "SNS publication failed"
        }), 503

    with get_connection() as connection:
        connection.execute(
            """UPDATE notifications
               SET status = 'published',
                   sns_message_id = ?,
                   error_description = NULL
               WHERE notification_id = ?""",
            (sns_message_id, notification_id)
        )

    return jsonify({
        "notification_id": notification_id,
        "appointment_id": appointment_id,
        "status": "published",
        "sns_message_id": sns_message_id
    }), 200 if is_retry else 201


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5003)

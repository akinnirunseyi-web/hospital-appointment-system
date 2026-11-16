from flask import Flask, jsonify
from database import get_connection, init_db

app = Flask(__name__)
init_db()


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


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5003)

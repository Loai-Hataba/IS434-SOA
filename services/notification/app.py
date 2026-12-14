import mysql.connector
import requests
from flask import Flask, jsonify, request

import config

app = Flask(__name__)

VALID_TYPES = ("CONFIRMED", "CANCELLED", "COMPLETED", "RESCHEDULED")


def get_db_connection():
    return mysql.connector.connect(**config.DB_CONFIG)


def error_response(status, code, message):
    return jsonify({"error": {"code": code, "message": message}}), status


@app.errorhandler(404)
def handle_404(e):
    return error_response(404, "NOT_FOUND", "Resource not found")


@app.errorhandler(405)
def handle_405(e):
    return error_response(405, "METHOD_NOT_ALLOWED", "Method not allowed")


@app.errorhandler(500)
def handle_500(e):
    return error_response(500, "INTERNAL_ERROR", "Unexpected server error")


# ---------- small helpers ----------

def read_json_body():
    if not request.is_json:
        return None
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else None


def is_positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


class DependencyError(Exception):
    """A service we depend on failed. Carries the HTTP error to return."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def fetch(url, what):
    # GET a JSON object from another service, or raise DependencyError
    try:
        response = requests.get(url, timeout=3)
    except requests.RequestException as exc:
        app.logger.error("Call to %s failed: %s", url, exc)
        raise DependencyError(503, "SERVICE_UNAVAILABLE", f"{what} service is unavailable")
    if response.status_code == 404:
        raise DependencyError(404, "NOT_FOUND", f"{what} not found")
    if response.status_code != 200:
        raise DependencyError(503, "SERVICE_UNAVAILABLE", f"Could not read from the {what} service")
    try:
        data = response.json()
    except ValueError:
        raise DependencyError(503, "SERVICE_UNAVAILABLE", f"Bad reply from the {what} service")
    if not isinstance(data, dict):
        raise DependencyError(503, "SERVICE_UNAVAILABLE", f"Bad reply from the {what} service")
    return data


def build_messages(notification_type, appointment_id, patient, doctor, slot, total):
    # Returns (subject, email_body, sms_text)
    clinic = config.CLINIC_NAME
    name = patient.get("name")
    when = f"{slot.get('slot_date')} at {slot.get('start_time')}"
    when_short = f"{slot.get('slot_date')} {slot.get('start_time')}"
    doctor_name = doctor.get("name")
    room = doctor.get("room")

    if notification_type == "CONFIRMED":
        word = "confirmed"
        body = (f"Dear {name}, your appointment with {doctor_name} is on {when}, "
                f"room {room}. Amount due: {total:.2f} EGP.")
        sms = f"{clinic}: Appt #{appointment_id} {word} {when_short}. Pay {total:.2f} EGP."
    elif notification_type == "CANCELLED":
        word = "cancelled"
        body = (f"Dear {name}, your appointment with {doctor_name} on {when} "
                f"has been cancelled.")
        sms = f"{clinic}: Appt #{appointment_id} {word} ({when_short})."
    elif notification_type == "COMPLETED":
        word = "completed"
        body = (f"Dear {name}, your visit with {doctor_name} on {when} is complete. "
                f"Thank you for choosing {clinic}.")
        sms = f"{clinic}: Appt #{appointment_id} {word}. Thank you."
    else:  # RESCHEDULED
        word = "rescheduled"
        body = (f"Dear {name}, your appointment with {doctor_name} has been moved to "
                f"{when}, room {room}.")
        sms = f"{clinic}: Appt #{appointment_id} {word} to {when_short}."

    subject = f"[{clinic}] Appointment #{appointment_id} {word}"
    return subject, body, sms


def log_two_rows(appointment_id, patient_id, notification_type, email_message, sms_message):
    # Both rows in one transaction: either 2 rows are logged or none
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO notification_log (appointment_id, patient_id, channel, type, message) "
            "VALUES (%s, %s, 'EMAIL', %s, %s)",
            (appointment_id, patient_id, notification_type, email_message),
        )
        cursor.execute(
            "INSERT INTO notification_log (appointment_id, patient_id, channel, type, message) "
            "VALUES (%s, %s, 'SMS', %s, %s)",
            (appointment_id, patient_id, notification_type, sms_message),
        )
        connection.commit()
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()


def find_notifications(patient_id):
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT notification_id, appointment_id, patient_id, channel, type, message, sent_at "
            "FROM notification_log WHERE patient_id = %s "
            "ORDER BY sent_at DESC, notification_id DESC",
            (patient_id,),
        )
        return cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()


# ---------- endpoints ----------

@app.get("/health")
def get_health():
    return jsonify({"service": "notification", "status": "UP"}), 200


@app.post("/api/notifications/send")
def send_notification():
    body = read_json_body()
    if body is None:
        return error_response(400, "VALIDATION_ERROR", "A JSON request body is required")

    appointment_id = body.get("appointment_id")
    notification_type = body.get("type")
    if not is_positive_int(appointment_id):
        return error_response(400, "VALIDATION_ERROR", "appointment_id must be a positive integer")
    if notification_type not in VALID_TYPES:
        return error_response(400, "VALIDATION_ERROR", f"type must be one of {', '.join(VALID_TYPES)}")

    try:
        # 1. Appointment -> patient_id, doctor_id, slot_id
        appointment = fetch(
            f"{config.APPOINTMENT_SERVICE_URL}/api/appointments/{appointment_id}",
            f"Appointment {appointment_id}",
        )
        patient_id = appointment.get("patient_id")
        doctor_id = appointment.get("doctor_id")
        slot_id = appointment.get("slot_id")

        # 2. Patient -> name, email, phone
        patient = fetch(f"{config.PATIENT_SERVICE_URL}/api/patients/{patient_id}", f"Patient {patient_id}")

        # 3. Doctor twice: doctor, then slot
        doctor = fetch(f"{config.DOCTOR_SERVICE_URL}/api/doctors/{doctor_id}", f"Doctor {doctor_id}")
        slot = fetch(f"{config.DOCTOR_SERVICE_URL}/api/slots/{slot_id}", f"Slot {slot_id}")

        # 4. Billing, CONFIRMED only
        total = None
        if notification_type == "CONFIRMED":
            invoice = fetch(
                f"{config.BILLING_SERVICE_URL}/api/billing/invoices/{appointment_id}",
                f"Invoice for appointment {appointment_id}",
            )
            try:
                total = float(invoice.get("total"))
            except (TypeError, ValueError):
                raise DependencyError(503, "SERVICE_UNAVAILABLE", "Bad invoice from the Billing service")
    except DependencyError as err:
        return error_response(err.status, err.code, err.message)

    # 5. Print EMAIL + SMS, log 2 rows
    subject, email_body, sms_text = build_messages(
        notification_type, appointment_id, patient, doctor, slot, total
    )
    print(f"EMAIL TO: {patient.get('email')}", flush=True)
    print(f"Subject: {subject}", flush=True)
    print(f"Body: {email_body}", flush=True)
    print(f"SMS TO: {patient.get('phone')} | {sms_text}", flush=True)
    print(flush=True)

    try:
        log_two_rows(
            appointment_id, patient_id, notification_type,
            f"Subject: {subject}\nBody: {email_body}", sms_text,
        )
    except mysql.connector.Error as exc:
        app.logger.error("Database error logging notification: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not log the notification")

    return jsonify({"logged": 2}), 201


@app.get("/api/notifications")
def get_notifications():
    patient_id = request.args.get("patient_id")
    if patient_id is None:
        return error_response(400, "VALIDATION_ERROR", "patient_id is required")
    if not patient_id.isascii() or not patient_id.isdigit() or int(patient_id) < 1:
        return error_response(400, "VALIDATION_ERROR", "patient_id must be a positive integer")

    try:
        rows = find_notifications(int(patient_id))
    except mysql.connector.Error as exc:
        app.logger.error("Database error reading notifications: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not read the notifications")

    for row in rows:
        row["sent_at"] = row["sent_at"].strftime("%Y-%m-%d %H:%M:%S")
    return jsonify(rows), 200


if __name__ == "__main__":
    app.run(port=config.SERVICE_PORT)

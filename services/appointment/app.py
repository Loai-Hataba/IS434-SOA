import mysql.connector
import requests
from flask import Flask, jsonify, request

import config

app = Flask(__name__)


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
    # bool is a subclass of int in Python, so True would pass without the second check
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def call_service(method, url, **kwargs):
    # Returns the response, or None if the other service is down or too slow
    try:
        return requests.request(method, url, timeout=3, **kwargs)
    except requests.RequestException as exc:
        app.logger.error("Call to %s failed: %s", url, exc)
        return None


def get_json(response):
    try:
        data = response.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def appointment_to_json(row):
    row["created_at"] = row["created_at"].strftime("%Y-%m-%d %H:%M:%S")
    row["updated_at"] = row["updated_at"].strftime("%Y-%m-%d %H:%M:%S")
    return row


# ---------- database functions (only the appointments table) ----------

APPOINTMENT_COLUMNS = "appointment_id, patient_id, doctor_id, slot_id, reason, status, created_at, updated_at"


def save_appointment(patient_id, doctor_id, slot_id, reason):
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO appointments (patient_id, doctor_id, slot_id, reason, status)
            VALUES (%s, %s, %s, %s, 'CONFIRMED')
            """,
            (patient_id, doctor_id, slot_id, reason or None),
        )
        appointment_id = cursor.lastrowid
        connection.commit()
        return appointment_id
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()


def set_status(appointment_id, status):
    # Used for compensation, so it never raises: it just returns True or False
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE appointments SET status = %s WHERE appointment_id = %s",
            (status, appointment_id),
        )
        connection.commit()
        return True
    except mysql.connector.Error as exc:
        app.logger.error("Could not set appointment %s to %s: %s", appointment_id, status, exc)
        return False
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()


def find_appointment(appointment_id):
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            f"SELECT {APPOINTMENT_COLUMNS} FROM appointments WHERE appointment_id = %s",
            (appointment_id,),
        )
        return cursor.fetchone()
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()


def find_patient_appointments(patient_id):
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            f"SELECT {APPOINTMENT_COLUMNS} FROM appointments WHERE patient_id = %s "
            "ORDER BY created_at DESC, appointment_id DESC",
            (patient_id,),
        )
        return cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()


def release_slot(slot_id):
    # Compensation: give the slot back. Never raises, just logs if it fails.
    response = call_service("PUT", f"{config.DOCTOR_SERVICE_URL}/api/slots/{slot_id}/release")
    if response is None or response.status_code != 200:
        app.logger.error("Could not release slot %s during compensation", slot_id)


# ---------- endpoints ----------

@app.get("/health")
def get_health():
    return jsonify({"service": "appointment", "status": "UP"}), 200


@app.post("/api/appointments/book")
def book_appointment():
    # Step 1: validate the body
    body = read_json_body()
    if body is None:
        return error_response(400, "VALIDATION_ERROR", "A JSON request body is required")

    patient_id = body.get("patient_id")
    doctor_id = body.get("doctor_id")
    slot_id = body.get("slot_id")
    reason = body.get("reason")

    if not (is_positive_int(patient_id) and is_positive_int(doctor_id) and is_positive_int(slot_id)):
        return error_response(400, "VALIDATION_ERROR", "patient_id, doctor_id and slot_id must be positive integers")
    if not isinstance(reason, str):
        return error_response(400, "VALIDATION_ERROR", "reason is required")
    reason = reason.strip()
    if len(reason) > 255:
        return error_response(400, "VALIDATION_ERROR", "reason must be at most 255 characters")

    # Step 2: the patient must exist
    response = call_service("GET", f"{config.PATIENT_SERVICE_URL}/api/patients/{patient_id}")
    if response is None:
        return error_response(503, "SERVICE_UNAVAILABLE", "Patient service is unavailable")
    if response.status_code == 404:
        return error_response(404, "NOT_FOUND", f"Patient {patient_id} not found")
    if response.status_code != 200:
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not check the patient")

    # Step 3: the slot must exist and belong to the requested doctor
    response = call_service("GET", f"{config.DOCTOR_SERVICE_URL}/api/slots/{slot_id}")
    if response is None:
        return error_response(503, "SERVICE_UNAVAILABLE", "Doctor service is unavailable")
    if response.status_code == 404:
        return error_response(404, "NOT_FOUND", f"Slot {slot_id} not found")
    if response.status_code != 200:
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not check the slot")
    slot = get_json(response)
    if slot.get("doctor_id") != doctor_id:
        return error_response(400, "VALIDATION_ERROR", f"Slot {slot_id} does not belong to doctor {doctor_id}")

    # The doctor's name and room are needed for the response. We ask now,
    # before reserving, so a failure here has nothing to undo.
    response = call_service("GET", f"{config.DOCTOR_SERVICE_URL}/api/doctors/{doctor_id}")
    if response is None:
        return error_response(503, "SERVICE_UNAVAILABLE", "Doctor service is unavailable")
    if response.status_code == 404:
        return error_response(404, "NOT_FOUND", f"Doctor {doctor_id} not found")
    if response.status_code != 200:
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not check the doctor")
    doctor = get_json(response)

    # Step 4: reserve the slot (the Doctor service does this safely)
    response = call_service("PUT", f"{config.DOCTOR_SERVICE_URL}/api/slots/{slot_id}/reserve")
    if response is None:
        return error_response(503, "SERVICE_UNAVAILABLE", "Doctor service is unavailable")
    if response.status_code == 409:
        return error_response(409, "SLOT_NOT_AVAILABLE", f"Slot {slot_id} is already booked")
    if response.status_code == 404:
        return error_response(404, "NOT_FOUND", f"Slot {slot_id} not found")
    if response.status_code != 200:
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not reserve the slot")

    # Step 5: save the appointment in our own table
    try:
        appointment_id = save_appointment(patient_id, doctor_id, slot_id, reason)
    except mysql.connector.Error as exc:
        app.logger.error("Database error saving appointment: %s", exc)
        release_slot(slot_id)  # compensation: nothing was saved, so free the slot
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not save the appointment")

    # Step 6: create the invoice. If this fails, undo everything.
    response = call_service(
        "POST",
        f"{config.BILLING_SERVICE_URL}/api/billing/invoices",
        json={"appointment_id": appointment_id, "patient_id": patient_id, "doctor_id": doctor_id},
    )
    if response is None or response.status_code != 201:
        release_slot(slot_id)
        set_status(appointment_id, "CANCELLED")
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not create the invoice, the booking was undone")
    invoice = get_json(response)

    # Step 7: send the notification. If this fails the booking still succeeds.
    response = call_service(
        "POST",
        f"{config.NOTIFICATION_SERVICE_URL}/api/notifications/send",
        json={"appointment_id": appointment_id, "type": "CONFIRMED"},
    )
    notification = "SENT" if response is not None and response.status_code == 201 else "FAILED"

    # Step 8: return the booking
    return jsonify({
        "appointment_id": appointment_id,
        "status": "CONFIRMED",
        "doctor": {
            "doctor_id": doctor_id,
            "name": doctor.get("name"),
            "room": doctor.get("room"),
        },
        "slot": {
            "slot_id": slot_id,
            "slot_date": slot.get("slot_date"),
            "start_time": slot.get("start_time"),
        },
        "invoice": {
            "total": invoice.get("total"),
            "insurance_covered": invoice.get("insurance_covered"),
            "booking_fee": invoice.get("booking_fee"),
        },
        "notification": notification,
    }), 201


@app.get("/api/appointments/<int:appointment_id>")
def get_appointment(appointment_id):
    try:
        appointment = find_appointment(appointment_id)
    except mysql.connector.Error as exc:
        app.logger.error("Database error reading appointment: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not read the appointment")
    if appointment is None:
        return error_response(404, "NOT_FOUND", f"Appointment {appointment_id} not found")
    return jsonify(appointment_to_json(appointment)), 200


@app.get("/api/appointments")
def get_patient_appointments():
    patient_id = request.args.get("patient_id")
    if patient_id is None:
        return error_response(400, "VALIDATION_ERROR", "patient_id is required")
    if not patient_id.isascii() or not patient_id.isdigit() or int(patient_id) < 1:
        return error_response(400, "VALIDATION_ERROR", "patient_id must be a positive integer")

    try:
        appointments = find_patient_appointments(int(patient_id))
    except mysql.connector.Error as exc:
        app.logger.error("Database error reading appointments: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not read the appointments")
    return jsonify([appointment_to_json(a) for a in appointments]), 200


if __name__ == "__main__":
    app.run(port=config.SERVICE_PORT)

from datetime import date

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

def update_slot_id(appointment_id, new_slot_id):
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE appointments SET slot_id = %s WHERE appointment_id = %s",
            (new_slot_id, appointment_id),
        )
        connection.commit()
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


def find_appointments(*, patient_id=None, doctor_id=None):
    column, value = ("patient_id", patient_id) if patient_id is not None else ("doctor_id", doctor_id)
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            f"SELECT {APPOINTMENT_COLUMNS} FROM appointments WHERE {column} = %s "
            "ORDER BY created_at DESC, appointment_id DESC",
            (value,),
        )
        return cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()


def release_slot(slot_id):
    # Report failed compensation so callers can flag inconsistent state.
    response = call_service("PUT", f"{config.DOCTOR_SERVICE_URL}/api/slots/{slot_id}/release")
    if response is None or response.status_code != 200:
        app.logger.error("Could not release slot %s during compensation", slot_id)
        return False
    return True

def undo_reschedule(old_slot_id, new_slot_id, old_slot_was_released):
    # Put things back the way they were. Never raises, it only logs.
    if old_slot_was_released:
        # The old slot was already freed, so take it back for this appointment
        response = call_service("PUT", f"{config.DOCTOR_SERVICE_URL}/api/slots/{old_slot_id}/reserve")
        if response is None or response.status_code != 200:
            app.logger.error("Could not re-reserve old slot %s while undoing a reschedule", old_slot_id)
    release_slot(new_slot_id)

def reserve_slot(slot_id):
    # Compensation for cancel: take the slot back. Never raises, just logs if it fails.
    response = call_service("PUT", f"{config.DOCTOR_SERVICE_URL}/api/slots/{slot_id}/reserve")
    if response is None or response.status_code != 200:
        app.logger.error("Could not re-reserve slot %s during compensation", slot_id)
        return False
    return True


def change_status(appointment_id, expected, new):
    # One UPDATE that only matches while the status is still `expected`,
    # so two requests at the same moment cannot both succeed.
    connection = cursor = None
    params = [new, appointment_id, expected]
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE appointments SET status = %s WHERE appointment_id = %s AND status = %s",
            params=params
        )
        connection.commit()
        return cursor.rowcount == 1
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()


def load_confirmed(appointment_id, action):
    # Step 1 of cancel and complete. Returns (appointment, error_response).
    try:
        appointment = find_appointment(appointment_id)
    except mysql.connector.Error as exc:
        app.logger.error("Database error reading appointment: %s", exc)
        return None, error_response(503, "SERVICE_UNAVAILABLE", "Could not read the appointment")
    if appointment is None:
        return None, error_response(404, "NOT_FOUND", f"Appointment {appointment_id} not found")
    if appointment["status"] != "CONFIRMED":
        return None, error_response(
            409, "INVALID_STATUS",
            f"Appointment {appointment_id} is {appointment['status']}, only a CONFIRMED appointment can be {action}",
        )
    return appointment, None


def send_notification(appointment_id, notification_type):
    # True if it was sent. A failed notification never fails the request.
    response = call_service(
        "POST",
        f"{config.NOTIFICATION_SERVICE_URL}/api/notifications/send",
        json={"appointment_id": appointment_id, "type": notification_type},
    )
    return response is not None and response.status_code == 201


def updated_appointment_response(appointment_id):
    try:
        appointment = find_appointment(appointment_id)
    except mysql.connector.Error as exc:
        app.logger.error("Database error reading appointment: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not read the appointment")
    return jsonify(appointment_to_json(appointment)), 200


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
        released = release_slot(slot_id)
        cancelled = set_status(appointment_id, "CANCELLED")
        if not (released and cancelled):
            app.logger.error("Booking %s requires manual reconciliation", appointment_id)
            return error_response(503, "SERVICE_UNAVAILABLE", "Booking failed and rollback was incomplete. Please contact the clinic.")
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


@app.put("/api/appointments/<int:appointment_id>/reschedule")
def reschedule_appointment(appointment_id):
    body = read_json_body()
    if body is None:
        return error_response(400, "VALIDATION_ERROR", "A JSON request body is required")
    new_slot_id = body.get("new_slot_id")
    if not is_positive_int(new_slot_id):
        return error_response(400, "VALIDATION_ERROR", "new_slot_id must be a positive integer")

    # 1. Load the appointment. Only a CONFIRMED one can be rescheduled.
    try:
        appointment = find_appointment(appointment_id)
    except mysql.connector.Error as exc:
        app.logger.error("Database error reading appointment: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not read the appointment")
    if appointment is None:
        return error_response(404, "NOT_FOUND", f"Appointment {appointment_id} not found")
    if appointment["status"] != "CONFIRMED":
        return error_response(409, "INVALID_STATUS",
                              f"Appointment {appointment_id} is {appointment['status']}, only CONFIRMED can be rescheduled")
    old_slot_id = appointment["slot_id"]
    if new_slot_id == old_slot_id:
        return error_response(400, "VALIDATION_ERROR", "The new slot is the same as the current slot")

    # 2. The new slot must exist and belong to the same doctor
    response = call_service("GET", f"{config.DOCTOR_SERVICE_URL}/api/slots/{new_slot_id}")
    if response is None:
        return error_response(503, "SERVICE_UNAVAILABLE", "Doctor service is unavailable")
    if response.status_code == 404:
        return error_response(404, "NOT_FOUND", f"Slot {new_slot_id} not found")
    if response.status_code != 200:
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not check the new slot")
    new_slot = get_json(response)
    if new_slot.get("doctor_id") != appointment["doctor_id"]:
        return error_response(400, "VALIDATION_ERROR", "The new slot must belong to the same doctor")

    # 3. Reserve the NEW slot first
    response = call_service("PUT", f"{config.DOCTOR_SERVICE_URL}/api/slots/{new_slot_id}/reserve")
    if response is None:
        return error_response(503, "SERVICE_UNAVAILABLE", "Doctor service is unavailable")
    if response.status_code == 409:
        return error_response(409, "SLOT_NOT_AVAILABLE", f"Slot {new_slot_id} is already booked")
    if response.status_code == 404:
        return error_response(404, "NOT_FOUND", f"Slot {new_slot_id} not found")
    if response.status_code != 200:
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not reserve the new slot")

    # 4. Then release the OLD slot. If that fails, give the new slot back.
    response = call_service("PUT", f"{config.DOCTOR_SERVICE_URL}/api/slots/{old_slot_id}/release")
    if response is None or response.status_code != 200:
        undo_reschedule(old_slot_id, new_slot_id, False)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not release the old slot, nothing was changed")

    # 5. Point the appointment at the new slot. If that fails, undo steps 3 and 4.
    try:
        update_slot_id(appointment_id, new_slot_id)
    except mysql.connector.Error as exc:
        app.logger.error("Database error rescheduling appointment: %s", exc)
        undo_reschedule(old_slot_id, new_slot_id, True)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not update the appointment, nothing was changed")

    # 6. Notify. If this fails the reschedule still succeeds. The invoice does not change.
    response = call_service(
        "POST",
        f"{config.NOTIFICATION_SERVICE_URL}/api/notifications/send",
        json={"appointment_id": appointment_id, "type": "RESCHEDULED"},
    )
    notification = "SENT" if response is not None and response.status_code == 201 else "FAILED"

    # 7. Return the updated appointment
    try:
        updated = find_appointment(appointment_id)
    except mysql.connector.Error as exc:
        app.logger.error("Database error re-reading appointment: %s", exc)
        updated = None
    if updated is None:
        updated = appointment
        updated["slot_id"] = new_slot_id
    result = appointment_to_json(updated)
    result["slot"] = {
        "slot_id": new_slot_id,
        "slot_date": new_slot.get("slot_date"),
        "start_time": new_slot.get("start_time"),
    }
    result["notification"] = notification
    return jsonify(result), 200


def doctor_schedule(doctor_id, day):
    if not doctor_id or not doctor_id.isascii() or not doctor_id.isdigit() or len(doctor_id) > 10 or int(doctor_id) < 1:
        return error_response(400, "VALIDATION_ERROR", "A positive doctor_id is required")
    try:
        if date.fromisoformat(day or "").isoformat() != day:
            raise ValueError
    except ValueError:
        return error_response(400, "VALIDATION_ERROR", "Use a valid date in YYYY-MM-DD format")

    try:
        rows = find_appointments(doctor_id=int(doctor_id))
    except mysql.connector.Error:
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not read the appointments")

    visits = []
    names = {}
    for row in rows:
        response = call_service("GET", f"{config.DOCTOR_SERVICE_URL}/api/slots/{row['slot_id']}")
        slot = get_json(response) if response is not None and response.status_code == 200 else {}
        if not slot.get("slot_date") or not slot.get("start_time") or slot.get("doctor_id") != row["doctor_id"]:
            return error_response(503, "SERVICE_UNAVAILABLE", "Could not load the appointment time")
        if slot["slot_date"] != day:
            continue

        patient_id = row["patient_id"]
        if patient_id not in names:
            response = call_service("GET", f"{config.PATIENT_SERVICE_URL}/api/patients/{patient_id}")
            profile = get_json(response) if response is not None and response.status_code == 200 else {}
            if not profile.get("name"):
                return error_response(503, "SERVICE_UNAVAILABLE", "Could not load the patient name")
            names[patient_id] = profile["name"]
        visits.append(dict(appointment_to_json(row), patient_name=names[patient_id],
                           slot_date=day, start_time=slot["start_time"]))
    return jsonify(sorted(visits, key=lambda visit: visit["start_time"]))


@app.get("/api/appointments")
def get_appointments():
    patient_id = request.args.get("patient_id")
    if "doctor_id" in request.args or "date" in request.args:
        if patient_id is not None:
            return error_response(400, "VALIDATION_ERROR", "Choose either a patient or a doctor's schedule")
        return doctor_schedule(request.args.get("doctor_id"), request.args.get("date"))
    if patient_id is None:
        return error_response(400, "VALIDATION_ERROR", "patient_id is required")
    if not patient_id.isascii() or not patient_id.isdigit() or int(patient_id) < 1:
        return error_response(400, "VALIDATION_ERROR", "patient_id must be a positive integer")

    try:
        appointments = find_appointments(patient_id=int(patient_id))
    except mysql.connector.Error as exc:
        app.logger.error("Database error reading appointments: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not read the appointments")
    return jsonify([appointment_to_json(a) for a in appointments]), 200


@app.put("/api/appointments/<int:appointment_id>/cancel")
def cancel_appointment(appointment_id):
    # Step 1: load it, it must exist and be CONFIRMED
    appointment, error = load_confirmed(appointment_id, "cancelled")
    if error:
        return error
    slot_id = appointment["slot_id"]

    # Step 2: set the status to CANCELLED
    try:
        changed = change_status(appointment_id, "CONFIRMED", "CANCELLED")
    except mysql.connector.Error as exc:
        app.logger.error("Database error cancelling appointment: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not cancel the appointment")
    if not changed:
        return error_response(409, "INVALID_STATUS", f"Appointment {appointment_id} is no longer CONFIRMED")

    # Step 3: release the slot (409 means it was already free, which is fine)
    response = call_service("PUT", f"{config.DOCTOR_SERVICE_URL}/api/slots/{slot_id}/release")
    if response is None or response.status_code not in (200, 409):
        set_status(appointment_id, "CONFIRMED")  # compensation: nothing else changed yet
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not release the slot, the cancellation was undone")

    # Step 4: cancel the invoice (409 means it was already cancelled, which is fine)
    response = call_service("PUT", f"{config.BILLING_SERVICE_URL}/api/billing/invoices/{appointment_id}/cancel")
    if response is None or response.status_code not in (200, 409):
        if not reserve_slot(slot_id):
            app.logger.error("Reconcile cancelled appointment %s and its invoice", appointment_id)
            return error_response(503, "SERVICE_UNAVAILABLE", "The slot could not be recovered. Please contact the clinic to check the invoice.")
        if not set_status(appointment_id, "CONFIRMED"):
            release_slot(slot_id)
            return error_response(503, "SERVICE_UNAVAILABLE", "Cancellation could not be reversed. Please contact the clinic.")
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not cancel the invoice, the cancellation was undone")

    # Step 5: notify. If this fails the cancellation still succeeds.
    send_notification(appointment_id, "CANCELLED")

    # Step 6: return the updated appointment
    return updated_appointment_response(appointment_id)


@app.put("/api/appointments/<int:appointment_id>/complete")
def complete_appointment(appointment_id):
    # Step 1: load it, it must exist and be CONFIRMED
    appointment, error = load_confirmed(appointment_id, "completed")
    if error:
        return error

    # Step 2: set the status to COMPLETED
    try:
        changed = change_status(appointment_id, "CONFIRMED", "COMPLETED")
    except mysql.connector.Error as exc:
        app.logger.error("Database error completing appointment: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not complete the appointment")
    if not changed:
        return error_response(409, "INVALID_STATUS", f"Appointment {appointment_id} is no longer CONFIRMED")

    # Step 3: add 1 to the patient's completed visits (this feeds the loyalty discount)
    response = call_service("PUT", f"{config.PATIENT_SERVICE_URL}/api/patients/{appointment['patient_id']}/visits")
    if response is None or response.status_code != 200:
        set_status(appointment_id, "CONFIRMED")  # compensation: the visit was not counted
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not update the patient's visits, the completion was undone")

    # Step 4: notify. If this fails the completion still succeeds.
    send_notification(appointment_id, "COMPLETED")

    # Step 5: return the updated appointment
    return updated_appointment_response(appointment_id)


if __name__ == "__main__":
    app.run(port=config.SERVICE_PORT)

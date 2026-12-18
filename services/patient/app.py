from urllib.parse import quote

from flask import Flask, jsonify, request
import mysql.connector
import requests
from werkzeug.security import check_password_hash, generate_password_hash
import re
import config
PHONE_RE = re.compile(r"01[0-9]{9}") #phone regex pattern


app = Flask(__name__)

def get_db_connection():
    return mysql.connector.connect(**config.DB_CONFIG)

def error_response(status, code, message):
    return jsonify({"error": {"code": code, "message": message}}), status

def read_json_body():
    if not request.is_json:
        return None
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else None

def validate_registration(body):
    name = body.get("name")
    email = body.get("email")
    phone = body.get("phone")
    password = body.get("password")
    plan_code = body.get("insurance_plan_code") or None

    if not isinstance(name, str) or not name.strip():
        return None, "Name is required"
    if len(name.strip()) > 100:
        return None, "Name must be at most 100 characters"
    if not isinstance(email, str) or "@" not in email:
        return None, "A valid email is required"
    if len(email.strip()) > 100:
        return None, "Email must be at most 100 characters"
    if not isinstance(phone, str) or not PHONE_RE.fullmatch(phone):
        return None, "Phone must be 11 digits starting with 01"
    if not isinstance(password, str) or len(password) < 6:
        return None, "Password must be at least 6 characters"
    if plan_code is not None and (not isinstance(plan_code, str) or not plan_code.strip()):
        return None, "Insurance plan code is invalid"

    return {
        "name": name.strip(),
        "email": email.strip(),
        "phone": phone,
        "password": password,
        "insurance_plan_code": plan_code.strip().upper() if plan_code else None,
    }, None

PROFILE_SQL = """SELECT patient_id, name, email, phone, insurance_plan_code, completed_visits
                 FROM patients WHERE patient_id = %s"""

def fetch_profile(patient_id):
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(PROFILE_SQL, (patient_id,))
        return cursor.fetchone()
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()

@app.get("/api/patients/<int:patient_id>")
def get_patient(patient_id):
    try:
        patient = fetch_profile(patient_id)
    except mysql.connector.Error as exc:
        app.logger.error("Database error reading patient: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not read the patient")
    if patient is None:
        return error_response(404, "NOT_FOUND", f"Patient {patient_id} not found")
    return jsonify(patient), 200

@app.put("/api/patients/<int:patient_id>/visits")
def add_visit(patient_id):
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE patients SET completed_visits = completed_visits + 1 WHERE patient_id = %s",
            (patient_id,),
        )
        connection.commit()
        found = cursor.rowcount == 1
    except mysql.connector.Error as exc:
        app.logger.error("Database error adding visit: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not update the patient")
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()
    if not found:
        return error_response(404, "NOT_FOUND", f"Patient {patient_id} not found")
    return get_patient(patient_id)


@app.get("/health")
def get_health():
    return jsonify({"service": "patient", "status": "UP"}), 200

@app.post("/api/patients/register")
def register_patient():
    body = read_json_body()
    if body is None:
        return error_response(400, "VALIDATION_ERROR", "A JSON request body is required")

    patient, validation_error = validate_registration(body)
    if validation_error:
        return error_response(400, "VALIDATION_ERROR", validation_error)

    plan_code = patient["insurance_plan_code"]
    if plan_code:
        try:
            response = requests.get(
                f"{config.BILLING_SERVICE_URL}/api/billing/plans/{quote(plan_code, safe='')}",
                timeout=3,
            )
        except requests.RequestException as exc:
            app.logger.error("Billing service unavailable during registration: %s", exc)
            return error_response(503, "SERVICE_UNAVAILABLE", "Could not verify the insurance plan")
        if response.status_code == 404:
            return error_response(400, "VALIDATION_ERROR", "Insurance plan was not found")
        if response.status_code != 200:
            app.logger.error("Billing service returned HTTP %s while validating a plan", response.status_code)
            return error_response(503, "SERVICE_UNAVAILABLE", "Could not verify the insurance plan")

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO patients (name, email, phone, password_hash, insurance_plan_code)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                patient["name"],
                patient["email"],
                patient["phone"],
                generate_password_hash(patient["password"]),
                patient["insurance_plan_code"],
            ),
        )
        patient_id = cursor.lastrowid
        connection.commit()
    except mysql.connector.IntegrityError as exc:
        if exc.errno == 1062:
            return error_response(409, "EMAIL_EXISTS", "An account with this email already exists")
        app.logger.error("Database error registering patient: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not create the patient account")
    except mysql.connector.Error as exc:
        app.logger.error("Database error registering patient: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not create the patient account")
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()

    return jsonify({
        "patient_id": patient_id,
        "name": patient["name"],
        "email": patient["email"],
        "phone": patient["phone"],
        "insurance_plan_code": patient["insurance_plan_code"],
        "completed_visits": 0,
    }), 201

@app.post("/api/patients/login")
def login_patient():
    body = read_json_body()
    if body is None:
        return error_response(400, "VALIDATION_ERROR", "A JSON request body is required")

    email = body.get("email")
    password = body.get("password")
    if not isinstance(email, str) or "@" not in email or not isinstance(password, str) or not password:
        return error_response(400, "VALIDATION_ERROR", "Email and password are required")

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT patient_id, name, password_hash FROM patients WHERE email = %s",
            (email.strip(),),
        )
        patient = cursor.fetchone()
    except mysql.connector.Error as exc:
        app.logger.error("Database error logging in patient: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not log in")
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()

    if patient is None or not check_password_hash(patient["password_hash"], password):
        return error_response(401, "INVALID_CREDENTIALS", "Email or password is incorrect")

    return jsonify({"patient_id": patient["patient_id"], "name": patient["name"]}), 200


@app.errorhandler(404)
def handle_404(e):
    return error_response(404, "NOT_FOUND", "Resource not found")

@app.errorhandler(405)
def handle_405(e):
    return error_response(405, "METHOD_NOT_ALLOWED", "Method not allowed")

@app.errorhandler(500)
def handle_500(e):
    return error_response(500, "INTERNAL_ERROR", "Unexpected server error")


@app.get("/api/patients/<int:patient_id>/appointments")
def get_patient_appointments(patient_id):
    # Profile + the list of appointments, which comes from the Appointment service.
    try:
        patient = fetch_profile(patient_id)
    except mysql.connector.Error as exc:
        app.logger.error("Database error reading patient: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not read the patient")
    if patient is None:
        return error_response(404, "NOT_FOUND", f"Patient {patient_id} not found")

    try:
        response = requests.get(
            f"{config.APPOINTMENT_SERVICE_URL}/api/appointments",
            params={"patient_id": patient_id},
            timeout=3,
        )
    except requests.RequestException as exc:
        app.logger.error("Appointment service unavailable: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Appointment service is unavailable")
    if response.status_code != 200:
        app.logger.error("Appointment service returned HTTP %s", response.status_code)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not read the appointments")
    try:
        appointments = response.json()
    except ValueError:
        return error_response(503, "SERVICE_UNAVAILABLE", "Bad reply from the Appointment service")
    if not isinstance(appointments, list):
        return error_response(503, "SERVICE_UNAVAILABLE", "Bad reply from the Appointment service")

    patient["appointments"] = appointments
    return jsonify(patient), 200

if __name__ == "__main__":
    app.run(port=config.SERVICE_PORT)

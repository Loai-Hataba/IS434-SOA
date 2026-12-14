from flask import Flask, request, jsonify
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import requests
import mysql.connector
import config
app = Flask(__name__) 

def get_db_connection():
    return mysql.connector.connect(**config.DB_CONFIG)


def invoice_to_json(invoice) :
    invoice ["consultation_fee"] = float(invoice ["consultation_fee"])
    invoice["loyalty_discount"] = float(invoice["loyalty_discount"])
    invoice["insurance_covered"] = float (invoice["insurance_covered"])
    invoice["booking_fee"] = float( invoice["booking_fee"])
    invoice ["total"] = float( invoice ["total"])
    invoice["created_at"] = invoice["created_at"].strftime("%Y-%m-%d")

    return invoice 

def error_response(status, code, message):
    return jsonify({"error": {"code": code, "message": message}}), status

@app.errorhandler(404) 
def handle_404(e): 
    return error_response(404, "NOT_FOUND" , "Resource Not found")


@app.errorhandler(405)
def handle_405(e): 
    return error_response(405, "METHOD_NOT_ALLOWED" ,"Method not allowed")

@app.errorhandler(500) 
def handle_500(e):
    return error_response(500, "INTERNAL_ERROR", "Unexpected server error")



@app.get("/api/billing/plans/<string:plan_code>")
def get_plan(plan_code):
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT plan_code, plan_name, coverage_percent, max_coverage
            FROM insurance_plans
            WHERE plan_code = %s
            """,
            (plan_code,),
        )
        plan = cursor.fetchone()
    except mysql.connector.Error as exc:
        app.logger.error("Database error reading insurance plan: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not read the insurance plan")
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None and connection.is_connected():
            connection.close()

    if plan is None:
        return error_response(404, "NOT_FOUND", f"Insurance plan {plan_code} not found")

    plan["coverage_percent"] = float(plan["coverage_percent"])
    plan["max_coverage"] = float(plan["max_coverage"])
    return jsonify(plan), 200



def round_money(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def read_ids(*names):
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return None, error_response(400, "VALIDATION_ERROR", "Request body must be a JSON object")
    for name in names:
        if type(body.get(name)) is not int or body[name] <= 0:
            return None, error_response(400, "VALIDATION_ERROR", f"{name} must be a positive integer")
    return [body[name] for name in names], None


def call_service(url, resource):
    message = f"Could not get the {resource.lower()} details"
    try:
        response = requests.get(url, timeout=3)
        if response.status_code == 404:
            return None, error_response(404, "NOT_FOUND", f"{resource} not found")
        if response.status_code != 200:
            return None, error_response(503, "SERVICE_UNAVAILABLE", message)
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        app.logger.error("Error calling %s: %s", url, exc)
        return None, error_response(503, "SERVICE_UNAVAILABLE", message)
    if not isinstance(data, dict):
        return None, error_response(503, "SERVICE_UNAVAILABLE", message)
    return data, None


def find_plan(plan_code):
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT coverage_percent, max_coverage FROM insurance_plans WHERE plan_code = %s",
            (plan_code,),
        )
        plan = cursor.fetchone()
        cursor.close()
    except mysql.connector.Error as exc:
        app.logger.error("Database error reading insurance plan: %s", exc)
        return None, error_response(503, "SERVICE_UNAVAILABLE", "Could not read the insurance plan")
    finally:
        if connection is not None and connection.is_connected():
            connection.close()

    if plan is None:
        return None, error_response(404, "NOT_FOUND", f"Insurance plan {plan_code} not found")
    return plan, None

def calculate_price(patient_id, doctor_id):
    
    doctor, error = call_service(f"{config.DOCTOR_SERVICE_URL}/api/doctors/{doctor_id}", "Doctor")
    if error:
        return None, error
    patient, error = call_service(f"{config.PATIENT_SERVICE_URL}/api/patients/{patient_id}", "Patient")
    if error:
        return None, error

    try:
        fee = round_money(Decimal(str(doctor["consultation_fee"])))
        completed_visits = int(patient["completed_visits"])
        plan_code = patient["insurance_plan_code"]
    except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
        app.logger.error("Unexpected data from another service: %r", exc)
        return None, error_response(503, "SERVICE_UNAVAILABLE", "Another service returned unexpected data")

    loyalty_discount = Decimal("0.00")
    if completed_visits >= config.LOYALTY_THRESHOLD:
        loyalty_discount = round_money(fee * config.LOYALTY_DISCOUNT_RATE)
    after_discount = fee - loyalty_discount

    insurance_covered = Decimal("0.00")
    if plan_code:
        plan, error = find_plan(plan_code)
        if error:
            return None, error
        covered = after_discount * plan["coverage_percent"] / Decimal("100")
        insurance_covered = round_money(min(covered, plan["max_coverage"]))

    price = {
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "consultation_fee": fee,
        "loyalty_discount": loyalty_discount,
        "insurance_plan": plan_code or None,
        "insurance_covered": insurance_covered,
        "booking_fee": config.BOOKING_FEE,
        "total": after_discount - insurance_covered + config.BOOKING_FEE,
    }
    return price, None


@app.post("/api/billing/quote")
def quote():
    ids, error = read_ids("patient_id", "doctor_id")
    if error:
        return error
    patient_id, doctor_id = ids
    price, error = calculate_price(patient_id, doctor_id)
    if error:
        return error
    for key, value in price.items():
        if isinstance(value, Decimal):
            price[key] = float(value)
    return jsonify(price), 200


@app.post("/api/billing/invoices")
def create_invoice():
    ids, error = read_ids("appointment_id", "patient_id", "doctor_id")
    if error:
        return error
    appointment_id, patient_id, doctor_id = ids
    price, error = calculate_price(patient_id, doctor_id)
    if error:
        return error

    db_conn = None
    try:
        db_conn = get_db_connection()
        cursor = db_conn.cursor(dictionary=True)
        cursor.execute(
            """
            INSERT INTO invoices (appointment_id, patient_id, consultation_fee,
                                  loyalty_discount, insurance_covered, booking_fee, total)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                appointment_id,
                patient_id,
                price["consultation_fee"],
                price["loyalty_discount"],
                price["insurance_covered"],
                price["booking_fee"],
                price["total"],
            ),
        )
        db_conn.commit()
        cursor.execute(
            "SELECT invoice_id, appointment_id, patient_id, consultation_fee, loyalty_discount, "
            "insurance_covered, booking_fee, total, status, created_at FROM invoices WHERE appointment_id = %s",
            (appointment_id,),
        )
        invoice = cursor.fetchone()
        cursor.close()
    except mysql.connector.IntegrityError as exc:
        
        if exc.errno == 1062:
            return error_response(409, "INVALID_STATUS", f"Appointment {appointment_id} already has an invoice")
        app.logger.error("Database error creating invoice: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not save the invoice")
    except mysql.connector.Error as exc:
        app.logger.error("Database error creating invoice: %s", exc)
        return error_response(503, "SERVICE_UNAVAILABLE", "Could not save the invoice")
    finally:
        if db_conn is not None and db_conn.is_connected():
            db_conn.close()

    return jsonify(invoice_to_json(invoice)), 201



@app.put("/api/billing/invoices/<int:appointment_id>/cancel")
def cancel_invoice(appointment_id) : 
    update_query ="UPDATE invoices SET status = 'CANCELLED'  WHERE appointment_id = %s AND status ='ISSUED'"
    select_query = "SELECT invoice_id, appointment_id, patient_id, consultation_fee, loyalty_discount, insurance_covered, booking_fee, total, status ,created_at  FROM invoices  where appointment_id = %s"
    db_conn = None 
    update_params =[appointment_id]
    select_params =[appointment_id]
    try: 
        db_conn = get_db_connection()
        cursor = db_conn.cursor(dictionary=True) 
        cursor.execute(update_query,update_params) 
        db_conn.commit()
        is_updated =  cursor.rowcount == 1 
        cursor.execute(select_query,select_params)
        invoice = cursor.fetchone()
        cursor.close ()
        
    except mysql.connector.Error as exc: 
        app.logger.error("Database error in get_slot: %s" , exc)
        return error_response(503 , "SERVICE_UNAVAILABLE","Could not read the invoice from the database")  
    finally:
        if db_conn is not None and db_conn.is_connected():
            db_conn.close()
            
    if invoice is None : 
        return error_response(404, "NOT_FOUND",f"Invoice with appointment_id {appointment_id} not found")
    if not is_updated:
        return error_response(409, "INVALID_STATUS", f"The invoice is already canceled")
    return jsonify(invoice_to_json(invoice)),200


@app.get("/api/billing/invoices/<int:appointment_id>")
def get_invoice(appointment_id) : 
    invoice = None
    select_query = "SELECT invoice_id, appointment_id, patient_id, consultation_fee, loyalty_discount, insurance_covered, booking_fee, status ,total, created_at  FROM invoices  where appointment_id = %s"
    db_conn = None 
    params =[appointment_id]
    try:
        db_conn =get_db_connection( )
        cursor = db_conn.cursor(dictionary=True) 
        cursor.execute(select_query,params=params)
        invoice = cursor.fetchone()
        cursor.close()
    except mysql.connector.Error as exc: 
          app.logger.error("Database error in get_doctor: %s", exc)
          return error_response(503, "SERVICE_UNAVAILABLE", "Could not read the invoice from the database")
    
    finally: 
        if db_conn is not None and db_conn.is_connected():
            db_conn.close()
    
    if invoice is None : 
        return error_response(404 , "NOT_FOUND" , f"Invoice for appointment_id {appointment_id} not found")
    
    return jsonify (invoice_to_json (invoice)) , 200

@app.get("/health") 
def get_health():
    return jsonify({"service" : "billing" , "status" : "UP"}) ,200





if (__name__ == "__main__") :
    app.run(port=config.SERVICE_PORT)
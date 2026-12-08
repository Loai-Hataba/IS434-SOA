from flask import Flask, request, jsonify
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


@app.post("/api/billing/quote")
def quote ():
    price_break_down = ""
    return price_break_down 


@app.put("/api/billing/invoices/<int:appointment_id>/cancel")
def cancel_invoice(appointment_id) : 
    update_query ="UPDATE invoices SET status = 'CANCELLED'  WHERE appointment_id = %s AND status ='ISSUED'"
    select_query = "SELECT invoice_id, appointment_id, patient_id, consultation_fee, loyalty_discount, insurance_covered, booking_fee, total, created_at  FROM invoices  where appointment_id = %s"
    db_conn = None 
    update_params =[appointment_id]
    select_params =[appointment_id]
    try: 
        db_conn = get_db_connection()
        cursor = db_conn.cursor(dictionary=True) 
        
        cursor.execute(update_query,update_params) 
        cursor.commit()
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
        return error_response(409, "INVOICE_NOT_ISSUED", f"The invoice is already canceled")
    return jsonify(invoice_to_json(invoice)),200


@app.get("/api/billing/invoices/<int:appointment_id>")
def get_invoice(appointment_id) : 
    invoice = None
    select_query = "SELECT invoice_id, appointment_id, patient_id, consultation_fee, loyalty_discount, insurance_covered, booking_fee, total, created_at  FROM invoices  where appointment_id = %s"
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
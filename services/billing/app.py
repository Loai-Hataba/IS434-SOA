from flask import Flask, request, jsonify
import mysql.connector
import config
app = Flask(__name__) 

def get_db_connection():
    return mysql.connector.connect(**config.DB_CONFIG)


def error_response(status, code, message):
    return jsonify({"error": {"code": code, "message": message}}), status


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




@app.get("/health") 
def get_health():
    return jsonify({"service" : "billing" , "status" : "UP"}) ,200





if (__name__ == "__main__") :
    app.run(port=config.SERVICE_PORT)
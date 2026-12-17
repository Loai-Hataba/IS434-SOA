import os
from dotenv import load_dotenv

# Notification Service - configuration (port 5005).
# This service calls Appointment, Patient, Doctor and Billing, so their URLs live here.

load_dotenv()

TEAM_NUMBER = "16"
CLINIC_NAME = f"MediBook-{TEAM_NUMBER}"

SERVICE_PORT = 5005

APPOINTMENT_SERVICE_URL = os.getenv("APPOINTMENT_SERVICE_URL", "http://localhost:5001")
DOCTOR_SERVICE_URL = os.getenv("DOCTOR_SERVICE_URL", "http://localhost:5002")
BILLING_SERVICE_URL = os.getenv("BILLING_SERVICE_URL", "http://localhost:5003")
PATIENT_SERVICE_URL = os.getenv("PATIENT_SERVICE_URL", "http://localhost:5004")

DB_CONFIG = {
    "host": os.getenv("DATABASE_HOST"),
    "user": os.getenv("DATABASE_USER_NAME"),
    "password": os.getenv("DATABASE_USER_PASSWORD"),
    "database": os.getenv("DATABASE_NAME"),
}

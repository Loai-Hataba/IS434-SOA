import os
from dotenv import load_dotenv

# Appointment Service - configuration (port 5001).
# This service is the orchestrator: it calls Patient, Doctor, Billing and Notification.

load_dotenv()

TEAM_NUMBER = "16"

SERVICE_PORT = 5001

DB_CONFIG = {
    "host": os.getenv("DATABASE_HOST"),
    "user": os.getenv("DATABASE_USER_NAME"),
    "password": os.getenv("DATABASE_USER_PASSWORD"),
    "database": os.getenv("DATABASE_NAME"),
}

DOCTOR_SERVICE_URL = os.getenv("DOCTOR_SERVICE_URL", "http://localhost:5002")
BILLING_SERVICE_URL = os.getenv("BILLING_SERVICE_URL", "http://localhost:5003")
PATIENT_SERVICE_URL = os.getenv("PATIENT_SERVICE_URL", "http://localhost:5004")
NOTIFICATION_SERVICE_URL = os.getenv("NOTIFICATION_SERVICE_URL", "http://localhost:5005")

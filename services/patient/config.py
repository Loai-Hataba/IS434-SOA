import os 
from dotenv import load_dotenv
# Patient Service (5004) validates plans through Billing and reads visits through Appointment.

load_dotenv() 

TEAM_NUMBER = "16"

SERVICE_PORT = 5004

DB_CONFIG = {
    "host": os.getenv("DATABASE_HOST"),
    "user": os.getenv("DATABASE_USER_NAME"),
    "password": os.getenv("DATABASE_USER_PASSWORD"), 
    "database": os.getenv("DATABASE_NAME"),
}

APPOINTMENT_SERVICE_URL = os.getenv("APPOINTMENT_SERVICE_URL", "http://localhost:5001")
BILLING_SERVICE_URL = os.getenv("BILLING_SERVICE_URL", "http://localhost:5003")

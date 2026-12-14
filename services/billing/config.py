import os 
from decimal import Decimal
from dotenv import load_dotenv
# Billing Service - configuration (port 5003).
# This service calls no other service, so there are no service URLs here.

load_dotenv()

TEAM_NUMBER = "16"

BOOKING_FEE = Decimal(20 + int(TEAM_NUMBER)).quantize(Decimal("0.01"))
LOYALTY_THRESHOLD = 3 + int(TEAM_NUMBER) % 3
LOYALTY_DISCOUNT_RATE = Decimal("0.10")

DOCTOR_SERVICE_URL = os.getenv("DOCTOR_SERVICE_URL", "http://localhost:5002")
PATIENT_SERVICE_URL = os.getenv("PATIENT_SERVICE_URL", "http://localhost:5004")
SERVICE_PORT = 5003

DB_CONFIG = {
    "host": os.getenv("DATABASE_HOST"),
    "user": os.getenv("DATABASE_USER_NAME"),
    "password": os.getenv("DATABASE_USER_PASSWORD"), 
    "database": os.getenv("DATABASE_NAME"),
}

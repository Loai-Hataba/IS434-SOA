import os 
from dotenv import load_dotenv
# Patients Service - configuration (port 5004).
# This service calls no other service, so there are no service URLs here.

load_dotenv() 

TEAM_NUMBER = "T"

SERVICE_PORT = 5004

DB_CONFIG = {
    "host": os.getenv("DATABASE_HOST"),
    "user": os.getenv("DATABASE_USER_NAME"),
    "password": os.getenv("DATABASE_USER_PASSWORD"), 
    "database": os.getenv("DATABASE_NAME"),
}

BILLING_SERVICE_URL = os.getenv("BILLING_SERVICE_URL", "http://localhost:5003")
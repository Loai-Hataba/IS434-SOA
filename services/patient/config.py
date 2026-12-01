import os 
from dotenv import load_dotenv
# Patients Service - configuration (port 5004).
# This service as of now is calling the billing service to get the insurance plan details (wallahy mesh ai ana ely kateb ahooo)

load_dotenv() 

TEAM_NUMBER = "16"

SERVICE_PORT = 5004

DB_CONFIG = {
    "host": os.getenv("DATABASE_HOST"),
    "user": os.getenv("DATABASE_USER_NAME"),
    "password": os.getenv("DATABASE_USER_PASSWORD"), 
    "database": os.getenv("DATABASE_NAME"),
}

BILLING_SERVICE_URL = os.getenv("BILLING_SERVICE_URL", "http://localhost:5003")
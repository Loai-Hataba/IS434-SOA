# medibook-16: Clinic Appointment System

IS434 Service-Oriented Architecture, team project. A booking and billing system for a private clinic, built as one Java JSP web app and five Python Flask microservices that talk to each other over REST/JSON.

## Team Work on Phase 1

| Name | Student ID | Worked ON |
| --- | --- | --- |
| Abdallah Mohammed | 20230231 | Project-Setup & Doctors Service |
| Mohammed Akram | 20230322 | Register & Login .jsp |
| Loai Hataba | 20230553 | Patient Service |
| Hossam Mohammed | 20230121 | Slots & index .jsp |

## Architecture

| Part | Port | Owns tables |
| --- | --- | --- |
| Web app (JSP + Servlets, Tomcat 10.x) | 8080 | none |
| Appointment Service | 5001 | `appointments` |
| Doctor & Schedule Service | 5002 | `doctors`, `slots` |
| Billing Service | 5003 | `insurance_plans`, `invoices` |
| Patient Service | 5004 | `patients` |
| Notification Service | 5005 | `notification_log` |
| MySQL 8.0, database `clinic_system` | 3306 | all tables (each owned by one service) |

## Repository structure

```
medibook-16/
  README.md
  .gitignore
  .env.example          copy to .env and fill in (never commit .env)
  database/
    schema.sql
    sample_data.sql
  services/
    appointment/   app.py  config.py  requirements.txt
    doctor/        app.py  config.py  requirements.txt
    billing/       ...
    patient/       ...
    notification/  ...
  webapp/               JSP/Servlet project
  postman/
    medibook-16.postman_collection.json
```

## Prerequisites

- Python 3.8 or newer
- MySQL Server 8.0
- Git
- Postman
- JDK 25 (LTS) and Apache Tomcat 10.x (only to run the web app)

## 1. Get the code

```bash
git clone https://github.com/Loai-Hataba/IS434-SOA.git
cd IS434-SOA
```

## 2. Set up the database

Run both files as the MySQL `root` user, from the repository root:

```bash
mysql -u root -p < database/schema.sql
mysql -u root -p < database/sample_data.sql
```

Check that it worked:

```sql
USE clinic_system;
SHOW TABLES;                          -- 7 tables
SELECT COUNT(*) FROM doctors;         -- 5
SELECT COUNT(*) FROM slots;           -- 20
SELECT COUNT(*) FROM insurance_plans; -- 3
```

`schema.sql` also creates the limited user `clinic_user` (SELECT, INSERT, UPDATE only). The services connect with this user, never with `root`.

To start from a clean database, drop it and run both files again:

```sql
DROP DATABASE IF EXISTS clinic_system;
```

## 3. Configure secrets

```bash
cp .env.example .env
```

Open `.env` and set `DATABASE_HOST`, `DATABASE_USER_NAME`, `DATABASE_USER_PASSWORD`, and `DATABASE_NAME` to match your local MySQL setup. The file is ignored by git, so every team member keeps their own copy.

## 4. Create the virtual environment

One shared virtual environment at the repository root is enough. It is not committed to git, so every team member creates their own.

**Windows (Git Bash):**

```bash
python -m venv .venv
source .venv/Scripts/activate
```

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

When it is active, the prompt starts with `(.venv)`. Check with `python --version` (3.8 or newer).

In Git Bash always use forward slashes in paths. Activate the environment again in every new terminal.

## 5. Install the dependencies

With the environment active, install each service's requirements:

```bash
pip install -r services/doctor/requirements.txt
pip install -r services/patient/requirements.txt
pip install -r services/billing/requirements.txt
pip install -r services/appointment/requirements.txt
pip install -r services/notification/requirements.txt
```

The Python libraries used by the project are `flask`, `mysql-connector-python`, `requests` and `werkzeug`.

## 6. Run the services

Each service runs in its own terminal. In every terminal, activate the virtual environment first, then start one service:

```bash
python services/doctor/app.py          # port 5002
python services/patient/app.py         # port 5004
python services/billing/app.py         # port 5003
python services/appointment/app.py     # port 5001
python services/notification/app.py    # port 5005
```

Check that a service is up:

```bash
curl http://localhost:5002/health
# {"service": "doctor", "status": "UP"}
```

Start order for full bookings: Doctor, Billing, Patient, Appointment, Notification. Services that call others return `503 SERVICE_UNAVAILABLE` when a dependency is down.

## 7. Create the test patients

Patients are never inserted with SQL, because their passwords must be hashed. Create them through the API using the Postman collection:

1. In Postman, import `postman/medibook-16.postman_collection.json`.
2. Make sure the Patient (5004) and Billing (5003) services are running.
3. Run a registration request to create a patient. Use the matching **Patient login** request to test login.

The collection has sample registrations for no insurance, BASIC, and GOLD plans. Re-running a registration for an existing email returns `EMAIL_EXISTS`.

## 8. Run the web app

Use JDK 25 (LTS), Maven 3.9.15 or newer, and Tomcat 10.1.x. In PowerShell, from the repository root, set `JAVA_HOME` to your JDK 25 installation and build the WAR:

```powershell
$env:JAVA_HOME = "C:\path\to\jdk-25"
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
mvn clean package
```

Deploy and start Tomcat (replace the path with your Tomcat installation):

```powershell
$env:CATALINA_HOME = "C:\path\to\apache-tomcat-10.1.x"
$env:CATALINA_BASE = $env:CATALINA_HOME
Copy-Item .\target\medibook.war "$env:CATALINA_HOME\webapps\medibook.war" -Force
& "$env:CATALINA_HOME\bin\startup.bat"
```

In separate PowerShell terminals, start MySQL and the two services needed for registration and login:

```powershell
.\.venv\Scripts\python.exe services\billing\app.py
```

```powershell
.\.venv\Scripts\python.exe services\patient\app.py
```

Open `http://localhost:8080/medibook/register.jsp` to create a patient, then `http://localhost:8080/medibook/login.jsp` to sign in. Patient registration and login travel through the Java servlets to the Patient Service (`POST /api/patients/register` and `POST /api/patients/login`). The Patient Service stores password hashes in MySQL and checks selected insurance plans through Billing (`GET /api/billing/plans/{plan_code}`). The service URLs default to `http://localhost:5004` and `http://localhost:5003`; override them with `PATIENT_SERVICE_URL` or `BILLING_SERVICE_URL` if needed.

### Changes in this update

- Set the Maven compiler target to Java 25 LTS.
- Connected the registration and login forms to the Patient Service and added a patient welcome page after login.
- Implemented patient registration/login with validation, hashed passwords, and MySQL persistence.
- Implemented Billing's insurance-plan lookup required by registration.
- Added the Patient login request to the Postman collection.
- Added focused Patient and Billing API tests.

Run the API tests from their service directories:

```powershell
cd services\patient
..\..\.venv\Scripts\python.exe -m unittest -v
cd ..\billing
..\..\.venv\Scripts\python.exe -m unittest -v
```

The doctor, booking, and slots JSP pages are still placeholders.

## Team rules (from the project brief)

- Each service touches only its own tables; other data comes from the other service's API.
- Every response is JSON; every error uses `{"error": {"code": "...", "message": "..."}}`.
- Calls between services use `requests` with `timeout=3`.
- SQL is always parameterized; passwords are always hashed and never returned.

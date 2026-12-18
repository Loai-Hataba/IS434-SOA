# medibook-16: Clinic Appointment System

IS434 Service-Oriented Architecture, team project. A booking and billing system for a private clinic, built as one Java JSP web app and five Python Flask microservices that talk to each other over REST/JSON.

## Team responsibilities through Phase 3

Based on the team roster and commit history through 80f1222. Features span multiple authors.

| Member | Student ID | Main contributions |
| --- | --- | --- |
| Abdallah Mohammed | 20230231 | Setup, schema and fixtures, Doctor service, Billing, initial cancel and complete flows, Postman |
| Mohammed Akram | 20230322 | Registration and login, booking and confirmation JSPs, doctor dashboard and schedule endpoint, navigation |
| Loai Hataba | 20230553 | Patient accounts and tests, appointment booking and lookup, rescheduling and recovery |
| Hossam Mohammed | 20230121 | Doctor and slot browsing, Notification, patient history endpoint, booking and management servlets, appointments and error pages |

Team 16 uses a 36.00 EGP booking fee, four completed visits for loyalty and a 10% discount before insurance. The V2 brief makes F1 mandatory and F2 a bonus. Both are implemented. Older notes under docs reflect earlier milestones.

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

- Python 3.10 or newer
- MySQL Server 8.0.18+
- Git
- Postman
- JDK 25 (LTS) and Apache Tomcat 10.x (only to run the web app)

## 1. Get the code

```bash
git clone https://github.com/Loai-Hataba/IS434-SOA.git
cd IS434-SOA
```

## 2. Set up the database

Use a fresh MySQL instance. Run these commands in Git Bash from the repository root as the MySQL administrator. The first script prints a generated password when it creates clinic_user. Save it privately for step 3. If that account exists, use its current password. Do not run sample_data.sql twice.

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

## 3. Configure secrets

```bash
cp .env.example .env
```

Quote the generated password in single quotes, escaping any embedded single quote or backslash. Open `.env` and set `DATABASE_HOST`, `DATABASE_USER_NAME`, `DATABASE_USER_PASSWORD`, and `DATABASE_NAME` to match your local MySQL setup. The file is ignored by git, so every team member keeps their own copy.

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

When it is active, the prompt starts with `(.venv)`. Check with `python --version` (3.10 or newer).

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

With JDK 21, build using `mvn "-Dmaven.compiler.release=21" package` instead. Use the same Java version to start Tomcat. Keep all five services running. Java reads service URLs from environment variables, while Flask also reads the project .env file.

Open http://localhost:8080/medibook/register.jsp using your configured Tomcat port.

## 9. Phase 3 demonstration

1. Register and sign in. Choose Cardiology, Dr. Mona Khaled and a free slot on 27 or 28 December 2026. Use returned slot IDs because insertion order can vary.
2. Check the quote. With no insurance and no loyalty discount the total is 636.00 EGP. Enter a reason and book. Check the invoice, console output and both notification rows.
3. Open My appointments. Reschedule a confirmed visit to a different free slot with the same doctor. Verify the invoice is unchanged. Cancel and rebook the released slot.
4. Open Doctor dashboard, choose the doctor and date and select Mark completed. Verify the completed visit count rises only once. This demo shares the patient login and has no separate doctor role. Use fictional records only.
5. On a disposable database, stop Billing before booking. Expect 503, a cancelled record and an available slot. Restart Billing. With Notification stopped, booking succeeds with notification FAILED. Restore it afterwards. When rollback itself fails, check appointment, slot and invoice together before retrying.

## 10. Tests

Run each suite separately from the project root in the activated environment because each service has its own app and config module.

```bash
python -m unittest discover -s services/patient
python -m unittest discover -s services/billing
python -m unittest discover -s services/appointment
```

Run the Postman Phase 3 workflow folder on a test database after registration. Set patient_id to an existing patient. Doctor 2 needs two free slots and doctor 3 needs one. The folder captures IDs for its requests. Run outage cases individually and restore each dependency afterwards. Set booked_appointment_id to a confirmed appointment and phase3_new to another free slot for its doctor.

## Team rules (from the project brief)

- Each service touches only its own tables; other data comes from the other service's API.
- Every response is JSON; every error uses `{"error": {"code": "...", "message": "..."}}`.
- Calls between services use `requests` with `timeout=3`.
- SQL is always parameterized; passwords are always hashed and never returned.

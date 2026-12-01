SOA Project: Clinic Appointment System 

# SOA Project: Clinic Appointment System 

- **Course:** IS434 Service-Oriented Architecture 

- **Type:** team programming project, up to 6 students per team 

- **Weight:** 15 marks of the course grade (graded out of 100) 

- **Submission:** 3 phases on Google Classroom, final submission Friday 18 December 2026 

- **Final discussion:** week starting Saturday 19 December 2026 

## 1. Overview 

You will build **MediBook** , a booking and billing system for a private clinic. Patients register and browse doctors. They pick an available time slot and book an appointment, then see the price after the loyalty discount and insurance coverage. They get a confirmation message and can later cancel the appointment. 

The system is split into **one Java JSP web application** (the user interface and API gateway) and **five Python Flask microservices** . Each service owns one business area and runs on its own port. Services talk to each other only through **REST APIs with JSON** . 

By the end of the project you will be able to: 

1. Split a business domain into independent services, each owning its own data. 

2. Build REST APIs in Flask with clear endpoints, status codes and JSON error messages. 

3. Call several backend services from a Java JSP/Servlet application. 

4. Compose services: one service calls others and combines their results. 

5. Handle failures between services (a service is down, a slot is already taken). 

6. Test and document services with Postman. 

Page 1 of 20 

SOA Project: Clinic Appointment System 

## 2. Architecture 



<!-- Start of picture text -->
Appointment coordinates the other four; each service owns its tables<br>Patient's browser<br>Web app: JSP + Serviets on Tomcat :8080<br>Servlets call the services over REST/JSON<br>Appointment Service :5001<br>Orchestrator: book, cancel, complete<br>owns appointments<br>REST calls<br>Doctor & Schedule Billing Patient Notification<br>:5002 :5003 25004 :5005<br>owns doctors, slots ‘owns insurance_plans, owns patients owns notification_log<br>calls no service invoices calls Billing, calls Appointment,<br>calls Doctor, Patient Appointment Patient, Doctor,<br>Billing<br>MySQL clinic_system: one database, every table owned by one service<br><!-- End of picture text -->

MediBook architecture · JSP app, 5 Flask services, 1 MySQL database 

The JSP app also calls Doctor & Schedule, Patient and Billing directly to show doctors, slots, prices and history. Billing, Patient and Notification also call each other (the "calls" line in each box). No service reads another service's tables. 

## 3. Teams, stack and ground rules 

### Teams 

- Every team has **up to 6 students** . All teams build **exactly the same system** , whatever their size. A smaller team does the same work with fewer people. 

- The team leader registers the team (names + IDs) through the team registration form on Google Classroom by **Thursday 26 November** . Every team then gets a **team number T** , which sets your team parameters below. Do not wait for T to start Phase 1: 

Page 2 of 20 

SOA Project: Clinic Appointment System 

keep T in **one constant** in each service's `config.py` and in the JSP app, and set it to your number when you receive it. 

Suggested split for 6 students: one owner for each of the 5 services and one owner for the JSP app. **Every student must be able to explain every part** in the final discussion, not only their own. 

Each student commits their own work to the team's GitHub repository (section 9). The commit history shows who built what. 

### Team parameters 

These values make each team's system slightly different. Use your own T everywhere they appear. A submission that uses another team's values gets zero for the affected parts. 

|Parameter|Value|Example for T = 7|
|---|---|---|
|Clinic name|`MediBook-T`|MediBook-7|
|Booking fee (EGP, never covered by insurance)|20 + T|27.00|
|Loyalty threshold (completed visits)|3 + (T mod 3)|4|
|Loyalty discount|10%|10%|



Page 3 of 20 

SOA Project: Clinic Appointment System 

### Technology stack and ports 

|Part|Technology|Port|
|---|---|---|
|Web app (UI + API gateway)|Java JSP + Jakarta Servlets on Apache Tomcat 10.x,<br>`java.net.http.HttpClient`|8080|
|Appointment Service|Python 3.8+ / Flask|5001|
|Doctor & Schedule Service|Python / Flask + MySQL|5002|
|Billing Service|Python / Flask + MySQL|5003|
|Patient Service|Python / Flask + MySQL|5004|
|Notification Service|Python / Flask + MySQL|5005|
|Database|MySQL 8.0, database<br>`clinic_system`|3306|



Python libraries: `flask` , `mysql-connector-python` , `requests` , `werkzeug` (for password hashing). For the JSP app, any IDE is fine (NetBeans, IntelliJ, Eclipse). 

### Ground rules (graded in every phase) 

1. **Each service owns its tables.** A service may run SQL only on its own tables (section 4). To get another service's data it must call that service's API. Reading another service's table directly loses the marks for that endpoint. 

2. **JSON everywhere.** Every response is JSON. Money is a number rounded to 2 decimals ( `150.00` ), dates are `YYYY-MM-DD` , times are `HH:MM` . 

3. **One error format.** Every error returns the right HTTP status and this body: 

```
{"error": {"code": "SLOT_NOT_AVAILABLE", "message": "Slot 12 is already
booked"}}
```

|Status|When|
|---|---|
|200 / 201|OK / created|
|400|Missing or invalid input (<br>`VALIDATION_ERROR`)|
|401|Wrong email or password (<br>`INVALID_CREDENTIALS`)|
|404|ID not found (<br>`NOT_FOUND`)|



Page 4 of 20 

SOA Project: Clinic Appointment System 

|Status|When|
|---|---|
|409|Conflict with current state (<br>`SLOT_NOT_AVAILABLE`,|
||`EMAIL_EXISTS`,<br>`INVALID_STATUS`)|
|503|A service you depend on is down or timed out<br>(<br>`SERVICE_UNAVAILABLE`)|



4. **Health check.** Every service has `GET /health` , which returns `{"service": "billing", "status": "UP"}` . 

5. **Calls between services** use `requests` with `timeout=3` . If the other service is down, return `503 SERVICE_UNAVAILABLE` . Never crash, and never answer with an HTML error page. 

6. **No hard-coded URLs scattered in the code.** Keep service URLs and DB settings in one `config.py` per service, and one `config.properties` (or constants class) in the JSP app. 

7. **Parameterized SQL only** ( `cursor.execute(sql, params)` ). Never build SQL by joining strings. 

8. **Passwords are stored hashed** ( `werkzeug.security.generate_password_hash` ), never as plain text, and never returned in any response. 

## 4. Database 

All tables live in one MySQL database, `clinic_system` , to keep setup simple. Each table still belongs to **exactly one service** (ground rule 1). Foreign keys exist only between tables of the same service. Across services, IDs are plain integers that you check by calling the other service's API. 

|Service|Owns tables|
|---|---|
|Doctor & Schedule (5002)|`doctors`,<br>`slots`|
|Patient (5004)|`patients`|
|Appointment (5001)|`appointments`|
|Billing (5003)|`insurance_plans`,<br>`invoices`|
|Notification (5005)|`notification_log`|



Page 5 of 20 

SOA Project: Clinic Appointment System 

### Schema 

```
CREATE DATABASE clinic_system;
USE clinic_system;
-- Doctor & Schedule Service
CREATE TABLE doctors (
  doctor_id        INT PRIMARY KEY AUTO_INCREMENT,
  name             VARCHAR(100) NOT NULL,
  specialty        VARCHAR(50)  NOT NULL,
  consultation_fee DECIMAL(10,2) NOT NULL,
  room             VARCHAR(20)
);
CREATE TABLE slots (
  slot_id    INT PRIMARY KEY AUTO_INCREMENT,
  doctor_id  INT  NOT NULL,
  slot_date  DATE NOT NULL,
  start_time TIME NOT NULL,
  status     ENUM('AVAILABLE','BOOKED') NOT NULL DEFAULT 'AVAILABLE',
  FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id),
  UNIQUE (doctor_id, slot_date, start_time)
);
-- Patient Service
CREATE TABLE patients (
  patient_id          INT PRIMARY KEY AUTO_INCREMENT,
  name                VARCHAR(100) NOT NULL,
  email               VARCHAR(100) NOT NULL UNIQUE,
  phone               VARCHAR(20)  NOT NULL,
  password_hash       VARCHAR(255) NOT NULL,
  insurance_plan_code VARCHAR(20)  NULL,      -- NULL = no insurance
  completed_visits    INT NOT NULL DEFAULT 0,
  created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
-- Appointment Service
CREATE TABLE appointments (
  appointment_id INT PRIMARY KEY AUTO_INCREMENT,
  patient_id     INT NOT NULL,
  doctor_id      INT NOT NULL,
  slot_id        INT NOT NULL,
  reason         VARCHAR(255),
```

Page 6 of 20 

SOA Project: Clinic Appointment System 

```
  status         ENUM('CONFIRMED','CANCELLED','COMPLETED') NOT NULL DEFAULT
'CONFIRMED',
  created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE
CURRENT_TIMESTAMP
);
-- Billing Service
CREATE TABLE insurance_plans (
  plan_code        VARCHAR(20) PRIMARY KEY,
  plan_name        VARCHAR(100) NOT NULL,
  coverage_percent DECIMAL(5,2)  NOT NULL,   -- e.g. 80.00 = 80%
  max_coverage     DECIMAL(10,2) NOT NULL    -- EGP cap per visit
);
CREATE TABLE invoices (
  invoice_id        INT PRIMARY KEY AUTO_INCREMENT,
  appointment_id    INT NOT NULL UNIQUE,
  patient_id        INT NOT NULL,
  consultation_fee  DECIMAL(10,2) NOT NULL,
  loyalty_discount  DECIMAL(10,2) NOT NULL,
  insurance_covered DECIMAL(10,2) NOT NULL,
  booking_fee       DECIMAL(10,2) NOT NULL,
  total             DECIMAL(10,2) NOT NULL,
  status            ENUM('ISSUED','CANCELLED') NOT NULL DEFAULT 'ISSUED',
  created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
-- Notification Service
CREATE TABLE notification_log (
  notification_id INT PRIMARY KEY AUTO_INCREMENT,
  appointment_id  INT NOT NULL,
  patient_id      INT NOT NULL,
  channel         ENUM('EMAIL','SMS') NOT NULL,
  type            VARCHAR(30) NOT NULL,      -- CONFIRMED, CANCELLED,
COMPLETED, ...
  message         TEXT NOT NULL,
  sent_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

Page 7 of 20 

SOA Project: Clinic Appointment System 

### Sample data 

```
INSERT INTO doctors (name, specialty, consultation_fee, room) VALUES
('Dr. Mona Khaled', 'Cardiology',  600.00, 'A-101'),
('Dr. Hany Fawzy',  'ENT',         350.00, 'A-102'),
('Dr. Salma Adel',  'Dermatology', 400.00, 'B-201'),
('Dr. Omar Nabil',  'Pediatrics',  300.00, 'B-202'),
('Dr. Laila Samir', 'Dentistry',   250.00, 'C-301');
-- 4 slots for every doctor (20 rows)
INSERT INTO slots (doctor_id, slot_date, start_time)
SELECT d.doctor_id, t.slot_date, t.start_time
FROM doctors d
CROSS JOIN (
  SELECT '2026-12-27' AS slot_date, '10:00:00' AS start_time
  UNION ALL SELECT '2026-12-27', '10:30:00'
  UNION ALL SELECT '2026-12-28', '11:00:00'
  UNION ALL SELECT '2026-12-28', '11:30:00'
) t;
INSERT INTO insurance_plans (plan_code, plan_name, coverage_percent,
max_coverage) VALUES
('BASIC', 'Basic Health',     50.00, 200.00),
('GOLD',  'Gold Care',        80.00, 500.00),
('STAFF', 'University Staff', 100.00, 300.00);
```

Do **not** insert patients with SQL: create them through `POST /api/patients/register` , so their passwords are hashed. Create at least 3 test patients: one with no insurance, one on `BASIC` and one on `GOLD` . 

Create a limited database user for your services: 

```
CREATE USER 'clinic_user'@'localhost' IDENTIFIED BY 'choose_a_password';
GRANT SELECT, INSERT, UPDATE ON clinic_system.* TO 'clinic_user'@'localhost';
FLUSH PRIVILEGES;
```

## 5. Service specifications 

All paths below are relative to the service's base URL, for example `http://localhost:5002` . Every endpoint follows the ground rules in section 3. Every error case listed must return the matching status and error code. 

Page 8 of 20 

SOA Project: Clinic Appointment System 

Three things that often go wrong with `mysql-connector-python` : 

- `DECIMAL` columns come back as Python `Decimal` , and `TIME` columns as `timedelta` . 

- Flask's `jsonify` cannot convert them. Convert them before returning, for example `float(fee)` and `(datetime.min + start_time).strftime('%H:%M')` . 

- `DATE` columns come back as `datetime.date` . Use `slot_date.isoformat()` to get `YYYY-MM-DD` . 

- Call `conn.commit()` after every `INSERT` or `UPDATE` , or your changes are lost. 

### 5.1 Doctor & Schedule Service (port 5002) 

Manages doctors and their time slots. It calls no other service. 

|Method|Path|Returns|Errors|
|---|---|---|---|
|GET|`/api/doctors?specialty=ENT`|List of doctors.<br>`specialty`is<br>optional.|none|
|GET|`/api/doctors/{doctor_id}`|One doctor|404|
|GET|`/api/doctors/{doctor_id}/slots?`<br>`date=2026-12-27`|**Available**slots<br>only, sorted by<br>date and time.<br>`date`is<br>optional.|404 if the doctor does<br>not exist|
|GET|`/api/slots/{slot_id}`|One slot with<br>its status|404|
|PUT|`/api/slots/{slot_id}/reserve`|Slot becomes<br>`BOOKED`|404, 409<br>`SLOT_NOT_AVAILABLE`|
|PUT|`/api/slots/{slot_id}/release`|Slot becomes|404, 409|
|||`AVAILABLE`|`INVALID_STATUS`|



Doctor JSON: `{"doctor_id": 1, "name": "Dr. Mona Khaled", "specialty": "Cardiology", "consultation_fee": 600.00, "room": "A-101"}` 

Slot JSON: `{"slot_id": 1, "doctor_id": 1, "slot_date": "2026-12-27", "start_time": "10:00", "status": "AVAILABLE"}` 

Page 9 of 20 

SOA Project: Clinic Appointment System 

**Business rule.** Two patients may click "Book" on the same slot at the same moment. Reserve in **one** statement and check how many rows changed: 

```
cursor.execute("UPDATE slots SET status='BOOKED' WHERE slot_id=%s AND
status='AVAILABLE'", (slot_id,))
```

```
if cursor.rowcount == 0:
```

```
    # slot does not exist (404) or is already booked (409)
```

Reading the status first and updating it afterwards is a bug: both requests can read `AVAILABLE` . 

### 5.2 Patient Service (port 5004) 

Manages patient accounts, login and visit history. 

|Method|Path|Body / returns|Errors|
|---|---|---|---|
|POST|`/api/patients/register`|Body:<br>`name`,<br>`email`,<br>`phone`,<br>`password`,<br>`insurance_plan_code`(optional). Returns<br>201 + the patient.|400, 409<br>`EMAIL_EXISTS`, 503|
|POST|`/api/patients/login`|Body:<br>`email`,<br>`password`. Returns<br>`{"patient_id": 3, "name": "..."}`.|400, 401<br>`INVALID_CREDENTIALS`|
|GET|`/api/patients/{patient_id}`|Profile: id, name, email, phone,<br>`insurance_plan_code`,<br>`completed_visits`|404|
|GET|`/api/patients/{patient_id}/appointments`|Profile + list of appointments,**by calling**<br>**the Appointment Service**|404, 503|
|PUT|`/api/patients/{patient_id}/visits`|Adds 1 to<br>`completed_visits`. Called by<br>the Appointment Service only.|404|



Validation on register: name not empty; email contains `@` ; phone is 11 digits starting with `01` ; password at least 6 characters. If `insurance_plan_code` is given, check it exists by calling Billing `GET /api/billing/plans/{plan_code}` . If the plan is not found, return 400. **Never** return `password_hash` in any response. 

### 5.3 Billing Service (port 5003) 

Calculates what the patient pays and keeps invoices. 

|Method|Path|Body / returns|Errors|
|---|---|---|---|
|GET|`/api/billing/plans/{plan_code}`|One insurance plan|404|



Page 10 of 20 

SOA Project: Clinic Appointment System 

|Method|Path|Body / returns|Errors|
|---|---|---|---|
|POST|`/api/billing/quote`|Body:<br>`patient_id`,<br>`doctor_id`. Returns<br>the price breakdown.<br>**Saves nothing.**|400, 404, 503|
|POST|`/api/billing/invoices`|Body:<br>`appointment_id`,<br>`patient_id`,|400, 404, 409 if<br>this appointment<br>already has an|
|||`doctor_id`. Same<br>calculation, saved as<br>an invoice. Returns<br>201.|invoice, 503|
|GET|`/api/billing/invoices/{appointment_id}`|The invoice|404|
|PUT|`/api/billing/invoices/{appointment_id}/canc`<br>`el`|Invoice status<br>becomes<br>`CANCELLED`|404, 409|



To calculate, Billing calls the **Doctor Service** (fee) and the **Patient Service** (plan and completed visits), then reads the plan from its own table: 

1. `fee` = the doctor's `consultation_fee` 

2. `loyalty_discount` = 10% of `fee` if `completed_visits` >= your loyalty threshold, otherwise 0 

3. `after_discount` = `fee` - `loyalty_discount` 

4. `insurance_covered` = `after_discount` * `coverage_percent` / 100, but not more than `max_coverage` . It is 0 if the patient has no plan. 

5. `booking_fee` = 20 + T (never covered by insurance) 

6. `total` = `after_discount` - `insurance_covered` + `booking_fee` 

Use Python's `Decimal` and round to 2 decimals. 

**Worked example (T = 7, threshold 4).** Dr. Mona Khaled (600.00), patient on `GOLD` with 5 completed visits: 

Page 11 of 20 

SOA Project: Clinic Appointment System 

```
{
  "patient_id": 3, "doctor_id": 1,
  "consultation_fee": 600.00,
  "loyalty_discount": 60.00,
  "insurance_plan": "GOLD",
  "insurance_covered": 432.00,
  "booking_fee": 27.00,
  "total": 135.00
}
```

Check: 600 - 60 = 540. 80% of 540 is 432, which is under the 500 cap. 540 - 432 + 27 = **135.00** . A `BASIC` patient with 0 visits seeing Dr. Hany Fawzy (350.00) pays 350 - 175 + 27 = **202.00** (50% of 350 is 175, under the 200 cap). 

### 5.4 Appointment Service (port 5001) 

Receives booking requests from the JSP app and coordinates the other services. 

|Method|Path|Body / returns|Errors|
|---|---|---|---|
|POST|`/api/appointments/book`|Body:<br>`patient_id`,<br>`doctor_id`,<br>`slot_id`,<br>`reason`.<br>Returns 201 (see<br>below).|400, 404, 409, 503|
|GET|`/api/appointments/{appointment_id}`|One appointment|404|
|GET|`/api/appointments?patient_id=3`|That patient's<br>appointments,<br>newest first|400 if<br>`patient_id`<br>is missing|
|PUT|`/api/appointments/{appointment_id}/cancel`|Cancels a<br>`CONFIRMED`<br>appointment|404, 409<br>`INVALID_STATUS`|
|PUT|`/api/appointments/{appointment_id}/complet`<br>`e`|Marks a<br>`CONFIRMED`<br>appointment<br>`COMPLETED`|404, 409<br>`INVALID_STATUS`|



The exact steps of `book` , `cancel` and `complete` are in section 6. Booking response: 

Page 12 of 20 

SOA Project: Clinic Appointment System 

```
{
```

- `"appointment_id": 15,` 

```
  "status": "CONFIRMED",
```

```
  "doctor": {"doctor_id": 1, "name": "Dr. Mona Khaled", "room": "A-101"},
  "slot": {"slot_id": 2, "slot_date": "2026-12-27", "start_time": "10:30"},
  "invoice": {"total": 135.00, "insurance_covered": 432.00, "booking_fee":
27.00},
```

- `"notification": "SENT"` 

```
}
```

### 5.5 Notification Service (port 5005) 

Builds and "sends" messages to the patient. It simulates email and SMS by printing to the console, and logs every message. 

|Method|Path|Body / returns|Errors|
|---|---|---|---|
|POST|`/api/notifications/send`|Body:<br>`appointment_id`,<br>`type`|400, 404,|
|||(<br>`CONFIRMED`,<br>`CANCELLED`,|503|
|||`COMPLETED`, or<br>`RESCHEDULED`for||
|||F2). Returns 201<br>`{"logged": 2}`.||
|GET|`/api/notifications?`|That patient's logged messages,|400|
||`patient_id=3`|newest first||



For one `send` , the service: 

1. Calls **Appointment** to get `patient_id` , `doctor_id` and `slot_id` . 

2. Calls **Patient** to get the name, email and phone. 

3. Calls **Doctor & Schedule** twice: once for the doctor's name and room, once for the slot's date and time. 

4. For `CONFIRMED` only, calls **Billing** to get the invoice total. 

5. Prints an EMAIL and an SMS to the console, and inserts **2 rows** in `notification_log` . 

```
EMAIL TO: sara@example.com
Subject: [MediBook-7] Appointment #15 confirmed
Body: Dear Sara, your appointment with Dr. Mona Khaled is on 2026-12-27 at
10:30, room A-101. Amount due: 135.00 EGP.
SMS TO: 01098765432 | MediBook-7: Appt #15 confirmed 2026-12-27 10:30. Pay
135.00 EGP.
```

Page 13 of 20 

SOA Project: Clinic Appointment System 

### 5.6 Two more required features 

Every team builds **both** features below in Phase 3. They are not optional. 

- **F1 Doctor dashboard.** A `doctor.jsp` page: pick a doctor and a date, see that day's appointments with patient names, and press "Mark completed" (which calls `complete` , section 6.3). Add the endpoint `GET /api/appointments?` 

- `doctor_id=1&date=2026-12-27` . The `appointments` table has no date column, so get each appointment's slot from the Doctor & Schedule Service and keep the ones on that date. 

- **F2 Reschedule.** `PUT /api/appointments/{id}/reschedule` with `new_slot_id` , same doctor only, for `CONFIRMED` appointments. Reserve the new slot **first** , then release the old one, then update the appointment's `slot_id` , then notify with type `RESCHEDULED` . The invoice does not change, because the doctor and the fee stay the 

- same. Add a Reschedule button on `my-appointments.jsp` . 

## 6. End-to-end flows 

These are the exact steps the Appointment Service runs. The failure handling is part of the grade: a booking must never leave a slot `BOOKED` with no appointment, or an appointment with no invoice. 

- 6.1 Book an appointment ( `POST /api/appointments/book` ) 

1. Validate the body: all four fields are present and the IDs are positive integers. If not, return **400** . 

2. Call Patient `GET /api/patients/{patient_id}` . If not found, return **404** . 

3. Call Doctor & Schedule `GET /api/slots/{slot_id}` . If not found, return **404** . If the slot's `doctor_id` is not the requested doctor, return **400** . 

4. Call `PUT /api/slots/{slot_id}/reserve` . If the slot is already booked, return **409** **`SLOT_NOT_AVAILABLE`** . 

5. Insert the appointment with status `CONFIRMED` in your own table. 

6. Call Billing `POST /api/billing/invoices` . 

   - If this fails, undo the earlier steps (compensation): release the slot, set the appointment to `CANCELLED` , and return **503** . 

7. Call Notification `POST /api/notifications/send` with type `CONFIRMED` . 

Page 14 of 20 

SOA Project: Clinic Appointment System 

If this fails, the booking **still succeeds** . Return `"notification": "FAILED"` in the response instead of `"SENT"` . 

8. Return **201** with the booking response (section 5.4). 

Note: in step 7 the Notification Service calls the Appointment Service back. This works because the appointment was already saved in step 5. 

### 6.2 Cancel ( `PUT /api/appointments/{id}/cancel` ) 

1. Load the appointment. If not found, return **404** . If its status is not `CONFIRMED` , return **409** **`INVALID_STATUS`** . 

2. Set the status to `CANCELLED` . 

3. Call Doctor & Schedule `PUT /api/slots/{slot_id}/release` . The slot can now be booked by someone else. 

4. Call Billing `PUT /api/billing/invoices/{appointment_id}/cancel` . 

5. Call Notification with type `CANCELLED` . If this fails, the cancellation still succeeds. 

6. Return **200** with the updated appointment. 

- 6.3 Complete a visit ( `PUT /api/appointments/{id}/complete` ) 

1. Load the appointment. If not found, return **404** . If its status is not `CONFIRMED` , return **409** **`INVALID_STATUS`** . 

2. Set the status to `COMPLETED` . 

3. Call Patient `PUT /api/patients/{patient_id}/visits` . This is how a patient reaches the loyalty discount. 

4. Call Notification with type `COMPLETED` . 

5. Return **200** . 

Test `complete` from Postman first. In Phase 3 it is also called from the doctor dashboard (F1). 

## 7. JSP frontend 

The JSP app is the only part the user sees. JSP pages never call Flask directly: every call goes through a **Servlet** , which uses `HttpClient` , reads the JSON reply, and forwards the data to a JSP page. Keep the logged-in `patient_id` in the `HttpSession` . Any page except login and register redirects to `login.jsp` when there is no session. 

Page 15 of 20 

SOA Project: Clinic Appointment System 

|Page|What it shows|Servlet and the service it calls|
|---|---|---|
|`register.jsp`|Registration form, with the<br>insurance plan as a<br>dropdown (none, BASIC,<br>GOLD, STAFF)|`RegisterServlet`calls Patient<br>`register`|
|`login.jsp`|Email + password|`LoginServlet`calls Patient<br>`login`,<br>then stores<br>`patient_id`in the<br>session|
|`index.jsp`|Doctors, with a filter by<br>specialty|`DoctorServlet`calls Doctor &<br>Schedule<br>`GET /api/doctors`|
|`slots.jsp`|Available slots for one doctor,<br>grouped by date|`SlotServlet`calls Doctor &<br>Schedule<br>`.../slots`|
|`book.jsp`|Booking summary +**price**<br>**breakdown**before<br>confirming, with a reason<br>field|`QuoteServlet`calls Billing<br>`quote`|
|`confirmation.jsp`|Appointment number, doctor,<br>room, date, time, total to pay,<br>notification status|`BookServlet`calls Appointment<br>`book`|
|`my-`<br>`appointments.jsp`|The patient's appointments<br>with status, with Cancel and<br>Reschedule buttons on<br>`CONFIRMED`ones|`MyAppointmentsServlet`calls<br>Patient<br>`.../appointments`;<br>`CancelServlet`calls Appointment<br>`cancel`|
|`doctor.jsp`(F1)|A doctor's appointments for<br>one date, with "Mark<br>completed"|`DoctorDashboardServlet`calls<br>Appointment|
|`error.jsp`|A friendly message built<br>from the service's<br>`error.message`|used by every servlet|



Rules for the JSP app: 

Build JSON with a library (Gson or `org.json` ), not with `String.format` . A name like `O"Brien` breaks hand-built JSON. 

Page 16 of 20 

SOA Project: Clinic Appointment System 

- Check the HTTP status of every reply. A 4xx or 5xx goes to `error.jsp` with the service's message, never to a Java stack trace. 

- If a service is down (connection refused), show "This service is temporarily unavailable, please try again". 

Show money with 2 decimals and the currency, for example `135.00 EGP` . 

## 8. Phases and timeline 

The project runs over the 5 remaining weeks, and each phase builds on the one before. Each phase is **submitted on Google Classroom** by its deadline and gets a provisional mark. There is **one discussion only** , in the week starting **Saturday 19 December** , where the whole system is examined and all marks are confirmed. 

|Phase|Work period|Build|Deadline (11:59<br>PM)|
|---|---|---|---|
|1.<br>Foundations|22 Nov to 2<br>Dec|Database + sample data; Doctor &<br>Schedule Service (all endpoints); Patient<br>Service (register, login, profile, visits);<br>Billing<br>`GET /plans`;<br>`/health`on all 5<br>services; JSP:<br>`register`,<br>`login`,<br>`index`,<br>`slots`|Wed 2 Dec|
|2. Booking|3 to 10 Dec|Billing (quote + invoices); Appointment<br>`book`+<br>`GET`endpoints; Notification<br>Service; JSP:<br>`book`,<br>`confirmation`|Thu 10 Dec|
|3. Full system|11 to 18 Dec|`cancel`and<br>`complete`; compensation<br>and 503 handling (section 6); Patient<br>`.../appointments`; JSP:<br>`my-`<br>`appointments`,<br>`error`; F1 doctor<br>dashboard and F2 reschedule; README|**Fri 18 Dec**<br>**(final)**|
|Discussion|19 to 24 Dec|Live demo of the full system + individual<br>questions|Your team's slot|



What "done" means for each phase: 

- **Phase 1:** every Phase 1 endpoint answers correctly in Postman, including its error cases. A patient can register, log in, browse doctors and see free slots in the browser. 

Page 17 of 20 

SOA Project: Clinic Appointment System 

- **Phase 2:** a logged-in patient books a slot from the browser and sees the correct price. The invoice and the two log rows exist in MySQL, and the EMAIL and SMS appear in the Notification console. 

- **Phase 3:** the whole system works end to end, including the doctor dashboard and reschedule. Stop one service and the rest still answer with clean 503 errors. A cancelled slot can be booked again. 

## 9. Deliverables, grading and academic integrity 

Deliverables (every phase) 

For each phase, **one student per team** submits on Google Classroom before the deadline: 

1. The link to your team's **public GitHub repository** . Every member pushes their own commits; a member with no commits will be asked about it in the discussion. 

2. A **.zip** of the repository at that point (the same content), named `medibook-TphaseN.zip` . 

The repository uses this structure: 

```
medibook-T/
  README.md                 team members + IDs, who owns what, how to run
  database/
    schema.sql
    sample_data.sql
  services/
    appointment/   app.py  config.py  requirements.txt
    doctor/        ...
    billing/       ...
    patient/       ...
    notification/  ...
  webapp/                   the JSP/Servlet project
  postman/
    medibook-T.postman_collection.json   one request per endpoint, error
cases included
```

In the final discussion, the team runs the system live on one laptop from the Phase 3 code. Have all 5 services, Tomcat and MySQL running before your slot starts. 

Page 18 of 20 

SOA Project: Clinic Appointment System 

### Grading (15 marks of the course grade) 

|Phase|Part|Marks (of 100)|
|---|---|---|
|1|Database schema + sample data|3|
|1|Doctor & Schedule Service, including the safe<br>`reserve`|6|
|1|Patient Service: validation, hashed passwords,<br>login|6|
|1|`/health`+ one error format on all services|2|
|1|JSP: register, login, index, slots|3|
||**Phase 1 total**|**20 (3 of 15)**|
|2|Billing: correct calculation with your team<br>parameters + invoices|11|
|2|Appointment<br>`book`(steps 1 to 8 of section 6.1)|12|
|2|Notification: calls 4 services, console output, 2 log<br>rows|9|
|2|JSP: book (price breakdown) + confirmation|5|
|2|Postman collection|3|
||**Phase 2 total**|**40 (6 of 15)**|
|3|`cancel`+<br>`complete`flows|4|
|3|Compensation + clean 503 when a service is down|5|
|3|JSP: my-appointments + error page|4|
|3|F1 doctor dashboard + F2 reschedule|4|
|3|README + final demo|3|
||**Phase 3 total**|**20 (3 of 15)**|
|Final|**Individual discussion**|**20 (3 of 15)**|
||**Total**|**100 (15)**|



Your project mark out of 15 = your mark out of 100, multiplied by 0.15. 

Page 19 of 20 

SOA Project: Clinic Appointment System 

Phase marks given after each Classroom submission are provisional. They are confirmed, or changed, in the final discussion. 

### Academic integrity 

- **Team parameters** (section 3) are part of the answer. Your clinic name, booking fee and loyalty threshold must match your team number everywhere: code, console output and invoices. 

- **Every student is examined individually** in the final discussion. You will be asked to explain a piece of code, change something live (for example the loyalty rule), or explain what happens when a given service is down. A student who cannot explain their own part gets at most half of the team mark for it. 

- You may use documentation, the lab material and AI tools to **learn** . You may not submit code you cannot explain. Identical code between teams is treated as copying for both teams. 

- A phase submitted after its deadline is not accepted. Nothing is accepted after Friday 18 December. 

Page 20 of 20 


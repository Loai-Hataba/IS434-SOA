# Notification Service

| | |
| --- | --- |
| **Port** | 5005 |
| **Tech** | Python / Flask + MySQL (`clinic_system`) |
| **Owns tables** | `notification_log` |
| **Calls other services** | Appointment, Patient, Doctor & Schedule, Billing |
| **Called by** | Appointment |
| **Phase** | 2 |

Builds and "sends" messages to the patient. It simulates email and SMS by printing to the console, and logs every message.

## Database table

```sql
CREATE TABLE notification_log (
  notification_id INT PRIMARY KEY AUTO_INCREMENT,
  appointment_id INT NOT NULL,
  patient_id INT NOT NULL,
  channel ENUM('EMAIL','SMS') NOT NULL,
  type VARCHAR(30) NOT NULL,   -- CONFIRMED, CANCELLED, COMPLETED, ...
  message TEXT NOT NULL,
  sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## Endpoints

| Method | Path | Body / returns | Errors |
| --- | --- | --- | --- |
| POST | `/api/notifications/send` | Body: `appointment_id`, `type` (`CONFIRMED`, `CANCELLED`, `COMPLETED`, or `RESCHEDULED` for F2). Returns 201 `{"logged": 2}`. | 400, 404, 503 |
| GET | `/api/notifications?patient_id=3` | That patient's logged messages, newest first | 400 |
| GET | `/health` | `{"service": "notification", "status": "UP"}` _(service name inferred; the PDF only shows `billing`)_ | none |

## What one `send` does

1. Calls **Appointment** to get `patient_id`, `doctor_id` and `slot_id`.
2. Calls **Patient** to get the name, email and phone.
3. Calls **Doctor & Schedule** twice: once for the doctor's name and room, once for the slot's date and time.
4. For `CONFIRMED` only, calls **Billing** to get the invoice total.
5. Prints an EMAIL and an SMS to the console, and inserts **2 rows** in `notification_log`.

## Example console output (T = 7)

```
EMAIL TO: sara@example.com
Subject: [MediBook-7] Appointment #15 confirmed
Body: Dear Sara, your appointment with Dr. Mona Khaled is on 2026-12-27 at 10:30, room A-101. Amount due: 135.00 EGP.

SMS TO: 01098765432 | MediBook-7: Appt #15 confirmed 2026-12-27 10:30. Pay 135.00 EGP.
```

The clinic name must be `medibook-16` with your own team number in all messages.

## Service calls

> Note: the PDF only says which services are called; the exact endpoints below are inferred from the other services' specs.

| Calls | Endpoint | Why |
| --- | --- | --- |
| Appointment (5001) | `GET /api/appointments/{id}` | `patient_id`, `doctor_id`, `slot_id` |
| Patient (5004) | `GET /api/patients/{id}` | Name, email, phone |
| Doctor (5002) | `GET /api/doctors/{id}`, `GET /api/slots/{id}` | Doctor name/room, slot date/time |
| Billing (5003) | `GET /api/billing/invoices/{appointment_id}` | Invoice total (CONFIRMED only) |

If any dependency is down or times out, return **503 `SERVICE_UNAVAILABLE`**. The PDF lists 400, 404 and 503 for `send` without saying when; the natural reading is 400 for a missing/invalid `appointment_id` or `type`, 404 for an unknown appointment, 503 for a dependency that is down.

## Common rules (apply to every service)

1. Each service owns its tables: run SQL only on your own tables and get other services' data by calling their APIs (reading another service's table directly loses the marks for that endpoint). Parameterized SQL only (`cursor.execute(sql, params)`). Every error case listed in a spec must return the matching status and error code.
2. Every response is JSON. Money = number rounded to 2 decimals; dates `YYYY-MM-DD`; times `HH:MM`.
3. Error format and statuses:

   ```json
   {"error": {"code": "SLOT_NOT_AVAILABLE", "message": "Slot 12 is already booked"}}
   ```

   | Status | When |
   | --- | --- |
   | 200 / 201 | OK / created |
   | 400 | `VALIDATION_ERROR` |
   | 401 | `INVALID_CREDENTIALS` |
   | 404 | `NOT_FOUND` |
   | 409 | `SLOT_NOT_AVAILABLE`, `EMAIL_EXISTS`, `INVALID_STATUS` |
   | 503 | `SERVICE_UNAVAILABLE` |

4. `GET /health` on every service.
5. Inter-service calls use `requests` with `timeout=3`; never crash, never return an HTML error page.
6. Service URLs and DB settings live in one `config.py`.
7. Call `conn.commit()` after every `INSERT`; `TIME`/`DATE`/`DECIMAL` values need conversion before `jsonify`.

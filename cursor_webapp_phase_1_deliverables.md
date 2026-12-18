# Webapp phase 1 deliverables
_Exported on 12/1/2026 at 22:17:53 GMT+2 from Grok Build (3.32.24)_

---

**User**

scan the whole repo to understand what we are missing (i know what we are missing its just so u can have context) only focus on this folder@webapp tell me whats missing from it according to phase 1 deliverables which are files register , login , index ,slots

thats my role is just continuing .jsp files and maybe u need to connect them somehow to other folders like postman or sevices idk, just dont edit anythign right now just tel me what missing to complete the .jsp fileswhich is frontend and like connect them to work my role is frontend only

---

**Grok Build**

I'll scan the repo with a focus on `webapp` and the Phase 1 JSP pages (register, login, index, slots), then report what's still missing for the frontend without changing any files.

Phase 1 asks for **four JSPs**: `register`, `login`, `index`, `slots`. In `webapp` you have three of those; **`slots.jsp` does not exist**. Register and login are already wired. Index is a stub. Nothing in the JSP layer talks to the Doctor service yet.

## What you have

| File | Status |
|---|---|
| `webapp/register.jsp` | Done as a UI, and it works |
| `webapp/login.jsp` | Done as a UI, and it works |
| `webapp/index.jsp` | File exists, but it is not a real home page |
| `webapp/slots.jsp` | **Missing** |
| `webapp/css/auth.css` | Auth styling only |

**Register / login already connect to the backend.** The forms post to `/register` and `/login`. `PatientAuthServlet` calls Patient Service (`POST /api/patients/register` and `POST /api/patients/login`). Success on login stores `patientId` / `patientName` in session and redirects to `index.jsp`. You do **not** call Postman from the pages; Postman is only for API testing.

JSPs never talk to MySQL. They go: **browser → servlet → Flask service**.

---

## What is missing for Phase 1 (your JSP role)

### 1. `slots.jsp` (the main gap)

This is the page Phase 1 still needs. It should show **available time slots for a doctor**, using Doctor & Schedule (port **5002**):

- `GET /api/doctors/{doctor_id}` — doctor name, specialty, fee, room  
- `GET /api/doctors/{doctor_id}/slots?date=YYYY-MM-DD` — available slots only (`date` optional)

Each slot looks like:

```json
{"slot_id": 1, "doctor_id": 1, "slot_date": "2026-12-27", "start_time": "10:00", "status": "AVAILABLE"}
```

Sample dates in the DB are **2026-12-27** and **2026-12-28**.

For Phase 1 you only need to **list** slots. Booking (`POST /api/appointments/book`) is Phase 2. A “Book” button can wait or be a dead control.

Gate it the same way as `index.jsp`: if there is no `patientId` in session, redirect to `login.jsp`.

### 2. `index.jsp` is incomplete

Right now it only says “Welcome, {name}”. For Phase 1 it should act as the logged-in home:

- List doctors from `GET /api/doctors` (optional `?specialty=ENT`)
- Link each doctor to `slots.jsp?doctor_id=...`
- Logout (clear session, go to `login.jsp`)
- Nav: home / slots (and later booking)

Doctors come back as:

```json
{"doctor_id": 1, "name": "Dr. Mona Khaled", "specialty": "Cardiology", "consultation_fee": 600.00, "room": "A-101"}
```

There are 5 sample doctors.

### 3. Wiring JSPs to services (you cannot finish this in JSP alone)

Register/login work because a **Java servlet** already exists. There is **no servlet** for doctors or slots. The browser should not call `http://localhost:5002` directly (CORS, and the brief wants the Java app as the client).

Someone (you or a teammate) needs a servlet similar to `PatientAuthServlet`, for example:

- `GET /doctors` → Flask `GET /api/doctors`
- `GET /doctors/{id}/slots` → Flask `GET /api/doctors/{id}/slots`

Then `index.jsp` / `slots.jsp` either:

- use that servlet (`request.getRequestDispatcher` / form GET), or  
- stay JSP-only with `java.net.http.HttpClient` in a scriptlet (same pattern as the servlet, messier).

`DOCTOR_SERVICE_URL` should default to `http://localhost:5002`, same idea as `PATIENT_SERVICE_URL`.

Until that exists, you can still **build the HTML/CSS** of `index.jsp` and `slots.jsp` with hardcoded sample doctors/slots, then swap in real data.

### 4. Small gaps on pages that already exist

- **No logout** anywhere.  
- **No links** from index to slots/doctors.  
- **Insurance plans** on register are hardcoded (`BASIC`, `GOLD`, `STAFF`). Billing `GET /plans` exists; loading that list is nicer but not required if the three codes match sample data.  
- Login/register decorative `.slots` list is **not** the slots page.  
- `index.jsp` reuses `auth.css` (login layout). A slots/doctors layout will need extra CSS.

---

## What you should not treat as your Phase 1 JSP work

- Postman collection  
- Python services (doctor is already marked done)  
- Appointment booking UI (`book.jsp` / `my-appointments.jsp`) — later phases  
- Editing `PatientAuthServlet` unless you add logout or a doctors servlet  

---

## Suggested page flow (frontend)

1. `register.jsp` → create account → `login.jsp?registered=1` **(done)**  
2. `login.jsp` → session → `index.jsp` **(done)**  
3. `index.jsp` → pick a doctor → `slots.jsp?doctor_id=1` **(missing)**  
4. `slots.jsp` → show available times **(missing)**  
5. Logout → `login.jsp` **(missing)**

**Bottom line:** Phase 1 JSP is missing **`slots.jsp` entirely**, and **`index.jsp` needs a doctor list plus a path into slots**. Register and login are already the working frontend. Connecting those two pages to live data needs a **Doctor servlet** (or equivalent HttpClient in JSP) pointing at port 5002; Postman is not part of that.

---

**User**

forget about log out it doesnt need a page we will handle it later just do slots.jsp for now and i will commit that once we know its done then we will move on to another file

---

**Grok Build**

I'll add `slots.jsp` only: login-gated, load a doctor's available slots from the Doctor service, and match the existing page style. No logout and no other files unless the page cannot work without them.

I'll add a self-contained `slots.jsp` that checks the session, loads doctors/slots from the Doctor service, and stays in the current design. CSS for the slot board will live in the page so we don't touch other files.

`slots.jsp` is in `webapp`. Nothing else was changed (no logout, no `index.jsp`).

**What it does**
- Redirects to login if there is no `patientId` in session.
- With no `doctor_id`: loads `GET /api/doctors` and lists doctors as links.
- With `?doctor_id=1`: loads that doctor and `GET /api/doctors/{id}/slots`.
- Optional date filter: `?doctor_id=1&date=2026-12-27`.
- Shows time + date for available slots only. No booking.

**How it connects**  
The JSP calls the Doctor service itself (`http://localhost:5002`, or `DOCTOR_SERVICE_URL`), same pattern as the register/login servlet. No Postman, no extra Java class.

**To try it**
1. Doctor service running on 5002, Tomcat serving the WAR.
2. Log in, then open `http://localhost:8080/medibook/slots.jsp`.
3. Sample slot dates in the DB are **2026-12-27** and **2026-12-28**.

I could not hit a live Tomcat from here, so this is untested in the browser until you deploy. After you confirm it, you can commit this file and we can do the next JSP.

---

**User**

how do i test this gimme complete details of how i run this whole thing

---

**Grok Build**

I'll pull the project's real ports, env, and run commands so the test steps match this repo.

To test `slots.jsp` you do **not** need all five Python services. You need **MySQL**, **Doctor (5002)**, **Patient (5004)**, **Billing (5003)** if you register a new account, **Maven**, and **Tomcat**. Appointment and Notification can stay off.

Work from the repo root: `d:\Hoss\github\IS434-SOA`. Use **separate PowerShell windows** for each long-running process.

---

## 0. One-time setup (skip if you already did this)

**Install:** Python 3.8+, MySQL 8.0, JDK 25, Maven 3.9.15+, Apache Tomcat 10.1.x.

**Database** (MySQL as root):

```sql
-- from the repo, in a MySQL client or:
-- mysql -u root -p < database/schema.sql
-- mysql -u root -p < database/sample_data.sql
```

That creates `clinic_system`, 5 doctors, 20 slots, insurance plans, and user `clinic_user`@`localhost`. After it works:

```sql
USE clinic_system;
SELECT COUNT(*) FROM doctors;  -- 5
SELECT COUNT(*) FROM slots;    -- 20
```

**`.env` at the repo root** (copy from `.env.example`). `load_dotenv()` reads this from the folder you start Python in, so always start services from the repo root. Typical values:

```
DATABASE_HOST=localhost
DATABASE_USER_NAME=clinic_user
DATABASE_USER_PASSWORD=
DATABASE_NAME=clinic_system
```

If `clinic_user` has an empty password in `schema.sql` and MySQL rejects that, either set a password on that user and put it in `.env`, or use a local user you already have with SELECT/INSERT/UPDATE on `clinic_system`.

**Python venv** (once):

```powershell
cd d:\Hoss\github\IS434-SOA
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r services/doctor/requirements.txt
pip install -r services/patient/requirements.txt
pip install -r services/billing/requirements.txt
```

If `Activate.ps1` is blocked: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

---

## 1. Start MySQL

Windows Services: **MySQL80** (or your MySQL service) → Start. Leave it running.

---

## 2. Start the three Flask services (3 terminals)

From the repo root, **do not `cd` into `services\...`**.

**Terminal A — Doctor (needed for slots):**

```powershell
cd d:\Hoss\github\IS434-SOA
.\.venv\Scripts\python.exe services\doctor\app.py
```

You want it listening on **5002**.

**Terminal B — Patient (needed for login):**

```powershell
cd d:\Hoss\github\IS434-SOA
.\.venv\Scripts\python.exe services\patient\app.py
```

Port **5004**.

**Terminal C — Billing (needed only if you register):**

```powershell
cd d:\Hoss\github\IS434-SOA
.\.venv\Scripts\python.exe services\billing\app.py
```

Port **5003**. Register checks the insurance plan against Billing.

**Health checks** (another PowerShell):

```powershell
curl http://localhost:5002/health
curl http://localhost:5004/health
curl http://localhost:5003/health
```

Doctor should look like `{"service":"doctors","status":"UP"}`.

**Prove slots exist without the JSP:**

```powershell
curl http://localhost:5002/api/doctors
curl http://localhost:5002/api/doctors/1/slots
curl "http://localhost:5002/api/doctors/1/slots?date=2026-12-27"
```

You should see JSON doctors and times like `10:00` / `10:30` on **2026-12-27** and **2026-12-28**. If this fails, `slots.jsp` will fail too.

---

## 3. Build the WAR and start Tomcat

`slots.jsp` is only in the running app after you **rebuild and redeploy**. Old `medibook.war` will not have it.

Replace the JDK and Tomcat paths with yours.

```powershell
cd d:\Hoss\github\IS434-SOA
$env:JAVA_HOME = "C:\path\to\jdk-25"
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
mvn clean package
```

Success creates `d:\Hoss\github\IS434-SOA\target\medibook.war`.

```powershell
$env:CATALINA_HOME = "C:\path\to\apache-tomcat-10.1.x"
$env:CATALINA_BASE = $env:CATALINA_HOME
Copy-Item .\target\medibook.war "$env:CATALINA_HOME\webapps\medibook.war" -Force
& "$env:CATALINA_HOME\bin\startup.bat"
```

Tomcat default: **http://localhost:8080**.

If Tomcat was already running, copy the WAR and wait a few seconds, or run `shutdown.bat` then `startup.bat` again.

---

## 4. Test `slots.jsp` in the browser

`slots.jsp` **requires a logged-in session**. Opening it first sends you to login.

1. Register (or skip if you already have an account):  
   [http://localhost:8080/medibook/register.jsp](http://localhost:8080/medibook/register.jsp)  
   Phone: 11 digits starting with `01`, password ≥ 6 characters. Insurance can be “No insurance”.

2. Login:  
   [http://localhost:8080/medibook/login.jsp](http://localhost:8080/medibook/login.jsp)

3. After login you land on `index.jsp` (welcome stub). Manually go to:  
   **[http://localhost:8080/medibook/slots.jsp](http://localhost:8080/medibook/slots.jsp)**

4. You should see the five doctors. Click one (e.g. Dr. Mona Khaled).

5. You should see available times. Filter date **2026-12-27** (sample data is in December 2026, not today).

6. Direct URLs after login:
   - `http://localhost:8080/medibook/slots.jsp?doctor_id=1`
   - `http://localhost:8080/medibook/slots.jsp?doctor_id=1&date=2026-12-27`

7. Logged-out check: close the browser (or use a private window) and open `slots.jsp` again → should bounce to `login.jsp`.

There is **no Book button** yet. Listing slots is the Phase 1 check.

---

## What you should see vs what is broken

| What happens | Meaning |
|---|---|
| Doctor list + times | Full path works: Tomcat → JSP → Doctor on 5002 → MySQL |
| Redirect to login | Expected if you are not signed in |
| “Doctor service is unavailable” | 5002 not running, started from the wrong folder (no `.env`), or DB connection failed |
| “Doctor not found” | Bad `doctor_id` |
| “No available slots on …” | Date has no sample rows (use 2026-12-27 / 2026-12-28) |
| 404 on `/medibook/slots.jsp` | WAR not rebuilt/redeployed after adding the file |
| Register fails, login works | Billing (5003) down; you can still log in with an existing patient |

---

## Minimum terminals for this test

1. MySQL (service)  
2. `python services\doctor\app.py`  
3. `python services\patient\app.py`  
4. `python services\billing\app.py` (only for register)  
5. Tomcat  

Do **not** use Postman for the JSP. Postman is only for hitting Flask directly.

After you change `slots.jsp` again: `mvn clean package`, copy `target\medibook.war` into Tomcat `webapps`, then refresh. Tomcat does not pick up JSP edits in the repo until you redeploy.

---

**User**

ok i just downloaded everything to start testing, lets test at eh very end when we are done with all files
continue after slots .jsp with the next file and after you are done tell me what should i put as the commit comment keep it simple one lineer even less then 1 line 

---

**Grok Build**

`slots.jsp` is in place. I’ll check the webapp and the page list so the next file is the one that should follow it, then I’ll give you a one-line commit message.

Phase 1 still has a stub `index.jsp`. I’ll turn it into the signed-in home: a doctor list that links into `slots.jsp`.

`index.jsp` is now the signed-in home page. After login, the patient sees the doctor list from the Doctor service (`GET /api/doctors`) and each doctor links to `slots.jsp?doctor_id=...`. There is an optional specialty filter. The page still sends anyone who is not logged in to `login.jsp`.

That finishes the four Phase 1 JSP files: `register`, `login`, `index`, and `slots`.

Commit comment:

`List doctors on the home page`

---

**User**

ok i want you to review everything again in the reposince some stuff changed from pulling plus understand the project guidelines and phase 1@docs @deliverables.txt , if everything is cool go ahead with next file 

---

**Grok Build**

I'll re-read the guidelines, Phase 1 deliverables, and the repo after the pull, then continue with the next file only if that still matches.

Phase 1 pages are in place, but the brief says JSPs must not call Flask themselves. I’ll move the doctor and slot calls into servlets, group slots by date, and add `book.jsp` as the next page.


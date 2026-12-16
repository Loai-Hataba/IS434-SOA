import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch
from urllib.parse import urlparse

import app

PORTS = {5001: "appointment", 5002: "doctor", 5003: "billing", 5004: "patient", 5005: "notification"}


class FakeDB:
    """Just enough of the appointments table for these tests."""

    def __init__(self):
        self.rows = {}

    def add(self, status="CONFIRMED", patient_id=3, doctor_id=1, slot_id=2, reason="checkup"):
        appointment_id = len(self.rows) + 1
        now = datetime(2026, 12, 16, 21, 0)
        self.rows[appointment_id] = dict(
            appointment_id=appointment_id, patient_id=patient_id, doctor_id=doctor_id,
            slot_id=slot_id, reason=reason, status=status, created_at=now, updated_at=now)
        return appointment_id

    def cursor(self, dictionary=False):
        return FakeCursor(self)

    def commit(self):
        pass

    def close(self):
        pass

    def is_connected(self):
        return True


class FakeCursor:
    def __init__(self, db):
        self.db = db
        self.rowcount = 0
        self.lastrowid = None
        self.result = None

    def execute(self, sql, params=()):
        sql = " ".join(sql.split())
        if sql.startswith("INSERT INTO appointments"):
            self.lastrowid = self.db.add(patient_id=params[0], doctor_id=params[1], slot_id=params[2], reason=params[3])
        elif sql.startswith("UPDATE appointments SET status = %s WHERE appointment_id = %s AND status = %s"):
            row = self.db.rows.get(params[1])
            if row and row["status"] == params[2]:
                row["status"] = params[0]
                self.rowcount = 1
        elif sql.startswith("UPDATE appointments SET status = %s WHERE appointment_id = %s"):
            self.db.rows[params[1]]["status"] = params[0]
            self.rowcount = 1
        elif "FROM appointments WHERE appointment_id = %s" in sql:
            self.result = self.db.rows.get(params[0])
        else:
            raise AssertionError("unexpected SQL: " + sql)

    def fetchone(self):
        return dict(self.result) if self.result else None

    def close(self):
        pass


class FakeServices:
    """Stands in for requests: records every call, can be 'down' or return a chosen status."""

    def __init__(self):
        self.calls = []
        self.down = set()
        self.status = {}  # (METHOD, path ending) -> status code

    def __call__(self, method, url, **kwargs):
        parsed = urlparse(url)
        service = PORTS[parsed.port]
        self.calls.append((service, method, parsed.path, kwargs.get("json")))
        if service in self.down:
            return None
        body, status = {}, 200
        if method == "GET" and parsed.path.startswith("/api/patients/"):
            body = {"patient_id": 3, "name": "Sara"}
        elif method == "GET" and parsed.path.startswith("/api/slots/"):
            body = {"slot_id": 2, "doctor_id": 1, "slot_date": "2026-12-27", "start_time": "10:30"}
        elif method == "GET" and parsed.path.startswith("/api/doctors/"):
            body = {"doctor_id": 1, "name": "Dr. Mona Khaled", "room": "A-101"}
        elif method == "POST" and parsed.path.endswith("/invoices"):
            body, status = {"total": 135.0, "insurance_covered": 432.0, "booking_fee": 36.0}, 201
        elif method == "POST" and parsed.path.endswith("/send"):
            status = 201
        for (m, ending), code in self.status.items():
            if m == method and parsed.path.endswith(ending):
                status = code
        reply = MagicMock(status_code=status)
        reply.json.return_value = body
        return reply

    def paths(self, service):
        return [(m, p) for s, m, p, _ in self.calls if s == service]

    def notification_types(self):
        return [j["type"] for s, _, _, j in self.calls if s == "notification"]


class AppointmentFlowTests(unittest.TestCase):
    def setUp(self):
        self.db = FakeDB()
        self.services = FakeServices()
        self.client = app.app.test_client()
        app.app.logger.disabled = True
        p1 = patch.object(app, "get_db_connection", return_value=self.db)
        p2 = patch.object(app, "call_service", self.services)
        p1.start(); p2.start()
        self.addCleanup(p1.stop); self.addCleanup(p2.stop)

    def status_of(self, appointment_id):
        return self.db.rows[appointment_id]["status"]

    # ---- cancel ----
    def test_cancel(self):
        appointment_id = self.db.add()
        response = self.client.put(f"/api/appointments/{appointment_id}/cancel")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "CANCELLED")
        self.assertEqual([c[1:3] for c in self.services.calls if c[0] != "notification"],
                         [("PUT", "/api/slots/2/release"), ("PUT", f"/api/billing/invoices/{appointment_id}/cancel")])
        self.assertEqual(self.services.notification_types(), ["CANCELLED"])

    def test_cancel_not_found(self):
        response = self.client.put("/api/appointments/99/cancel")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["error"]["code"], "NOT_FOUND")

    def test_cancel_wrong_status(self):
        for status in ("CANCELLED", "COMPLETED"):
            response = self.client.put(f"/api/appointments/{self.db.add(status=status)}/cancel")
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.get_json()["error"]["code"], "INVALID_STATUS")
        self.assertEqual(self.services.calls, [])

    def test_cancel_doctor_down_is_undone(self):
        appointment_id = self.db.add()
        self.services.down.add("doctor")
        response = self.client.put(f"/api/appointments/{appointment_id}/cancel")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["error"]["code"], "SERVICE_UNAVAILABLE")
        self.assertEqual(self.status_of(appointment_id), "CONFIRMED")
        self.assertEqual(self.services.paths("billing"), [])

    def test_cancel_billing_down_is_undone(self):
        appointment_id = self.db.add()
        self.services.down.add("billing")
        response = self.client.put(f"/api/appointments/{appointment_id}/cancel")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.status_of(appointment_id), "CONFIRMED")
        self.assertEqual(self.services.paths("doctor"),
                         [("PUT", "/api/slots/2/release"), ("PUT", "/api/slots/2/reserve")])

    def test_cancel_survives_notification_failure(self):
        appointment_id = self.db.add()
        self.services.down.add("notification")
        response = self.client.put(f"/api/appointments/{appointment_id}/cancel")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.status_of(appointment_id), "CANCELLED")

    # ---- complete ----
    def test_complete(self):
        appointment_id = self.db.add(patient_id=3)
        response = self.client.put(f"/api/appointments/{appointment_id}/complete")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "COMPLETED")
        self.assertEqual(self.services.paths("patient"), [("PUT", "/api/patients/3/visits")])
        self.assertEqual(self.services.notification_types(), ["COMPLETED"])

    def test_complete_errors(self):
        self.assertEqual(self.client.put("/api/appointments/99/complete").status_code, 404)
        for status in ("CANCELLED", "COMPLETED"):
            response = self.client.put(f"/api/appointments/{self.db.add(status=status)}/complete")
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.get_json()["error"]["code"], "INVALID_STATUS")

    def test_complete_patient_down_is_undone(self):
        appointment_id = self.db.add()
        self.services.down.add("patient")
        response = self.client.put(f"/api/appointments/{appointment_id}/complete")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.status_of(appointment_id), "CONFIRMED")
        self.assertEqual(self.services.notification_types(), [])

    def test_complete_survives_notification_failure(self):
        appointment_id = self.db.add()
        self.services.status[("POST", "/send")] = 503
        response = self.client.put(f"/api/appointments/{appointment_id}/complete")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.status_of(appointment_id), "COMPLETED")

    # ---- existing book flow: compensation ----
    BOOK = {"patient_id": 3, "doctor_id": 1, "slot_id": 2, "reason": "checkup"}

    def test_book(self):
        response = self.client.post("/api/appointments/book", json=self.BOOK)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["notification"], "SENT")
        self.assertEqual(self.status_of(1), "CONFIRMED")

    def test_book_invoice_failure_undoes_everything(self):
        self.services.status[("POST", "/invoices")] = 503
        response = self.client.post("/api/appointments/book", json=self.BOOK)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.status_of(1), "CANCELLED")
        self.assertIn(("PUT", "/api/slots/2/release"), self.services.paths("doctor"))
        self.assertEqual(self.services.notification_types(), [])


if __name__ == "__main__":
    unittest.main()

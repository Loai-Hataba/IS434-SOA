import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch
from urllib.parse import urlparse

import mysql.connector

import app


class FakeResponse:
    def __init__(self, status_code, data=None):
        self.status_code = status_code
        self._data = data

    def json(self):
        if self._data is None:
            raise ValueError("no json")
        return self._data


SLOT = {"slot_id": 2, "doctor_id": 1, "slot_date": "2026-12-27", "start_time": "10:30", "status": "AVAILABLE"}
DOCTOR = {"doctor_id": 1, "name": "Dr. Mona Khaled", "specialty": "Cardiology", "consultation_fee": 600.0, "room": "A-101"}
INVOICE = {"invoice_id": 1, "total": 135.0, "insurance_covered": 432.0, "booking_fee": 27.0}

# (method, path) -> (status, json). A missing key means "that service is down".
DEFAULT_ROUTES = {
    ("GET", "/api/patients/7"): (200, {"patient_id": 7, "name": "Sara"}),
    ("GET", "/api/slots/2"): (200, SLOT),
    ("GET", "/api/doctors/1"): (200, DOCTOR),
    ("PUT", "/api/slots/2/reserve"): (200, SLOT),
    ("PUT", "/api/slots/2/release"): (200, SLOT),
    ("POST", "/api/billing/invoices"): (201, INVOICE),
    ("POST", "/api/notifications/send"): (201, {"logged": 2}),
}


def make_call_service(overrides=None):
    routes = dict(DEFAULT_ROUTES)
    routes.update(overrides or {})
    calls = []

    def fake(method, url, **kwargs):
        path = urlparse(url).path
        calls.append((method, path, kwargs))
        result = routes.get((method, path))
        if result is None:
            return None
        status, data = result
        return FakeResponse(status, data)

    fake.calls = calls
    return fake


def paths(fake):
    return [(method, path) for method, path, _ in fake.calls]


def mock_connection(fetchone=None, fetchall=None, lastrowid=15):
    cursor = MagicMock()
    cursor.fetchone.return_value = fetchone
    cursor.fetchall.return_value = fetchall if fetchall is not None else []
    cursor.lastrowid = lastrowid
    connection = MagicMock()
    connection.cursor.return_value = cursor
    connection.is_connected.return_value = True
    return connection, cursor


def valid_booking(**overrides):
    body = {"patient_id": 7, "doctor_id": 1, "slot_id": 2, "reason": "Chest pain"}
    body.update(overrides)
    return body


class BaseTest(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()

    def assert_error(self, response, status, code):
        self.assertEqual(response.status_code, status)
        self.assertTrue(response.is_json, "error response must be JSON")
        self.assertEqual(response.get_json()["error"]["code"], code)

    def run_book(self, overrides=None, db=None, **post_kwargs):
        if not post_kwargs:
            post_kwargs = {"json": valid_booking()}
        fake = make_call_service(overrides)
        connection, cursor = db if db is not None else mock_connection()
        with patch.object(app, "call_service", fake), \
                patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.post("/api/appointments/book", **post_kwargs)
        return response, fake, cursor


class BookSuccessTests(BaseTest):
    def test_booking_returns_201_with_full_body(self):
        response, fake, cursor = self.run_book()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json(), {
            "appointment_id": 15,
            "status": "CONFIRMED",
            "doctor": {"doctor_id": 1, "name": "Dr. Mona Khaled", "room": "A-101"},
            "slot": {"slot_id": 2, "slot_date": "2026-12-27", "start_time": "10:30"},
            "invoice": {"total": 135.0, "insurance_covered": 432.0, "booking_fee": 27.0},
            "notification": "SENT",
        })

    def test_steps_run_in_the_right_order(self):
        _, fake, _ = self.run_book()
        self.assertEqual(paths(fake), [
            ("GET", "/api/patients/7"),
            ("GET", "/api/slots/2"),
            ("GET", "/api/doctors/1"),
            ("PUT", "/api/slots/2/reserve"),
            ("POST", "/api/billing/invoices"),
            ("POST", "/api/notifications/send"),
        ])

    def test_appointment_is_saved_with_parameters(self):
        _, _, cursor = self.run_book()
        sql, params = cursor.execute.call_args.args
        self.assertIn("INSERT INTO appointments", sql)
        self.assertEqual(params, (7, 1, 2, "Chest pain"))

    def test_billing_and_notification_get_the_right_bodies(self):
        _, fake, _ = self.run_book()
        calls = {(m, p): kwargs for m, p, kwargs in fake.calls}
        self.assertEqual(calls[("POST", "/api/billing/invoices")]["json"],
                         {"appointment_id": 15, "patient_id": 7, "doctor_id": 1})
        self.assertEqual(calls[("POST", "/api/notifications/send")]["json"],
                         {"appointment_id": 15, "type": "CONFIRMED"})

    def test_blank_reason_is_allowed(self):
        response, _, _ = self.run_book(json=valid_booking(reason="   "))
        self.assertEqual(response.status_code, 201)


class BookValidationTests(BaseTest):
    def assert_rejected(self, **post_kwargs):
        response, fake, cursor = self.run_book(**post_kwargs)
        self.assert_error(response, 400, "VALIDATION_ERROR")
        self.assertEqual(fake.calls, [], "no service should be called")
        cursor.execute.assert_not_called()

    def test_non_json_body(self):
        self.assert_rejected(data="hello", content_type="text/plain")

    def test_malformed_json(self):
        self.assert_rejected(data="{bad", content_type="application/json")

    def test_array_body(self):
        self.assert_rejected(json=[1, 2, 3])

    def test_missing_fields(self):
        for field in ["patient_id", "doctor_id", "slot_id", "reason"]:
            with self.subTest(field=field):
                body = valid_booking()
                del body[field]
                self.assert_rejected(json=body)

    def test_ids_must_be_positive_integers(self):
        for bad in [0, -1, "7", 7.5, True, None, [7]]:
            for field in ["patient_id", "doctor_id", "slot_id"]:
                with self.subTest(field=field, value=bad):
                    self.assert_rejected(json=valid_booking(**{field: bad}))

    def test_reason_must_be_a_string(self):
        self.assert_rejected(json=valid_booking(reason=123))

    def test_reason_too_long(self):
        self.assert_rejected(json=valid_booking(reason="x" * 256))


class BookFailureTests(BaseTest):
    def test_unknown_patient_returns_404(self):
        response, fake, cursor = self.run_book({("GET", "/api/patients/7"): (404, {})})
        self.assert_error(response, 404, "NOT_FOUND")
        self.assertNotIn(("PUT", "/api/slots/2/reserve"), paths(fake))

    def test_patient_service_down_returns_503(self):
        response, fake, _ = self.run_book({("GET", "/api/patients/7"): None})
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")

    def test_patient_service_error_returns_503(self):
        response, _, _ = self.run_book({("GET", "/api/patients/7"): (500, {})})
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")

    def test_unknown_slot_returns_404(self):
        response, fake, _ = self.run_book({("GET", "/api/slots/2"): (404, {})})
        self.assert_error(response, 404, "NOT_FOUND")
        self.assertNotIn(("PUT", "/api/slots/2/reserve"), paths(fake))

    def test_slot_of_another_doctor_returns_400(self):
        other = dict(SLOT, doctor_id=3)
        response, fake, cursor = self.run_book({("GET", "/api/slots/2"): (200, other)})
        self.assert_error(response, 400, "VALIDATION_ERROR")
        self.assertNotIn(("PUT", "/api/slots/2/reserve"), paths(fake))
        cursor.execute.assert_not_called()

    def test_doctor_service_down_on_slot_lookup_returns_503(self):
        response, _, _ = self.run_book({("GET", "/api/slots/2"): None})
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")

    def test_doctor_lookup_failure_returns_503_before_reserving(self):
        response, fake, _ = self.run_book({("GET", "/api/doctors/1"): None})
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")
        self.assertNotIn(("PUT", "/api/slots/2/reserve"), paths(fake))

    def test_slot_already_booked_returns_409(self):
        response, fake, cursor = self.run_book({("PUT", "/api/slots/2/reserve"): (409, {})})
        self.assert_error(response, 409, "SLOT_NOT_AVAILABLE")
        cursor.execute.assert_not_called()
        self.assertNotIn(("POST", "/api/billing/invoices"), paths(fake))
        self.assertNotIn(("PUT", "/api/slots/2/release"), paths(fake))

    def test_reserve_when_doctor_service_dies_returns_503(self):
        response, _, cursor = self.run_book({("PUT", "/api/slots/2/reserve"): None})
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")
        cursor.execute.assert_not_called()


class CompensationTests(BaseTest):
    def test_database_failure_releases_the_slot(self):
        connection, cursor = mock_connection()
        cursor.execute.side_effect = mysql.connector.Error("db down")
        response, fake, _ = self.run_book(db=(connection, cursor))
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")
        self.assertIn(("PUT", "/api/slots/2/release"), paths(fake))
        self.assertNotIn(("POST", "/api/billing/invoices"), paths(fake))

    def assert_booking_undone(self, response, fake, cursor):
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")
        self.assertIn(("PUT", "/api/slots/2/release"), paths(fake))
        updates = [c.args for c in cursor.execute.call_args_list if "UPDATE appointments" in c.args[0]]
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0][1], ("CANCELLED", 15))
        self.assertNotIn(("POST", "/api/notifications/send"), paths(fake))

    def test_billing_down_undoes_the_booking(self):
        response, fake, cursor = self.run_book({("POST", "/api/billing/invoices"): None})
        self.assert_booking_undone(response, fake, cursor)

    def test_billing_error_undoes_the_booking(self):
        response, fake, cursor = self.run_book({("POST", "/api/billing/invoices"): (500, {})})
        self.assert_booking_undone(response, fake, cursor)

    def test_billing_conflict_undoes_the_booking(self):
        response, fake, cursor = self.run_book({("POST", "/api/billing/invoices"): (409, {})})
        self.assert_booking_undone(response, fake, cursor)

    def test_failed_release_during_compensation_does_not_crash(self):
        overrides = {("POST", "/api/billing/invoices"): None, ("PUT", "/api/slots/2/release"): None}
        response, _, _ = self.run_book(overrides)
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")

    def test_notification_down_still_returns_201_failed(self):
        response, _, cursor = self.run_book({("POST", "/api/notifications/send"): None})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["notification"], "FAILED")
        self.assertEqual(response.get_json()["status"], "CONFIRMED")

    def test_notification_error_still_returns_201_failed(self):
        response, fake, _ = self.run_book({("POST", "/api/notifications/send"): (503, {})})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["notification"], "FAILED")
        self.assertNotIn(("PUT", "/api/slots/2/release"), paths(fake))


ROW = {
    "appointment_id": 15, "patient_id": 7, "doctor_id": 1, "slot_id": 2,
    "reason": "Chest pain", "status": "CONFIRMED",
    "created_at": datetime(2026, 12, 1, 10, 0, 0), "updated_at": datetime(2026, 12, 1, 10, 5, 0),
}


class GetAppointmentTests(BaseTest):
    def test_get_one(self):
        connection, _ = mock_connection(fetchone=dict(ROW))
        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.get("/api/appointments/15")
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["appointment_id"], 15)
        self.assertEqual(body["status"], "CONFIRMED")
        self.assertEqual(body["created_at"], "2026-12-01 10:00:00")

    def test_get_one_not_found(self):
        connection, _ = mock_connection(fetchone=None)
        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.get("/api/appointments/999")
        self.assert_error(response, 404, "NOT_FOUND")

    def test_get_one_database_down(self):
        with patch.object(app, "get_db_connection", side_effect=mysql.connector.Error("db down")):
            response = self.client.get("/api/appointments/15")
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")

    def test_list_for_patient(self):
        second = dict(ROW, appointment_id=16)
        connection, cursor = mock_connection(fetchall=[dict(second), dict(ROW)])
        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.get("/api/appointments?patient_id=7")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([a["appointment_id"] for a in response.get_json()], [16, 15])
        sql, params = cursor.execute.call_args.args
        self.assertIn("ORDER BY created_at DESC", sql)
        self.assertEqual(params, (7,))

    def test_list_empty(self):
        connection, _ = mock_connection(fetchall=[])
        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.get("/api/appointments?patient_id=7")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), [])

    def test_list_requires_patient_id(self):
        with patch.object(app, "get_db_connection") as get_connection:
            response = self.client.get("/api/appointments")
        self.assert_error(response, 400, "VALIDATION_ERROR")
        get_connection.assert_not_called()

    def test_list_rejects_bad_patient_id(self):
        for bad in ["abc", "0", "-1", "1.5", "", "\u0661"]:
            with self.subTest(patient_id=bad):
                with patch.object(app, "get_db_connection") as get_connection:
                    response = self.client.get("/api/appointments", query_string={"patient_id": bad})
                self.assert_error(response, 400, "VALIDATION_ERROR")
                get_connection.assert_not_called()

    def test_list_database_down(self):
        with patch.object(app, "get_db_connection", side_effect=mysql.connector.Error("db down")):
            response = self.client.get("/api/appointments?patient_id=7")
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")


class GeneralTests(BaseTest):
    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"service": "appointment", "status": "UP"})

    def test_unknown_route_is_json_404(self):
        self.assert_error(self.client.get("/api/nope"), 404, "NOT_FOUND")

    def test_wrong_method_is_json_405(self):
        self.assert_error(self.client.get("/api/appointments/book"), 405, "METHOD_NOT_ALLOWED")
        self.assert_error(self.client.delete("/health"), 405, "METHOD_NOT_ALLOWED")

    def test_unexpected_exception_is_json_500(self):
        with patch.object(app, "find_appointment", side_effect=RuntimeError("boom")):
            response = self.client.get("/api/appointments/15")
        self.assert_error(response, 500, "INTERNAL_ERROR")


if __name__ == "__main__":
    unittest.main()

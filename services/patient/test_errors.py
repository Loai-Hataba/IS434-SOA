import unittest
from unittest.mock import MagicMock, patch

import mysql.connector
import requests

import app


def mock_connection(fetchone=None, rowcount=1, lastrowid=1):
    cursor = MagicMock()
    cursor.fetchone.return_value = fetchone
    cursor.rowcount = rowcount
    cursor.lastrowid = lastrowid
    connection = MagicMock()
    connection.cursor.return_value = cursor
    connection.is_connected.return_value = True
    return connection, cursor


def valid_registration(**overrides):
    body = {
        "name": "Test Patient",
        "email": "patient@example.com",
        "phone": "01012345678",
        "password": "securepass",
    }
    body.update(overrides)
    return body


PROFILE = {
    "patient_id": 7,
    "name": "Test Patient",
    "email": "patient@example.com",
    "phone": "01012345678",
    "insurance_plan_code": None,
    "completed_visits": 2,
}


class BaseTest(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()

    def assert_error(self, response, status, code):
        self.assertEqual(response.status_code, status)
        self.assertTrue(response.is_json, "error response must be JSON, not HTML")
        error = response.get_json()["error"]
        self.assertEqual(error["code"], code)
        self.assertTrue(error["message"])


class ErrorHandlerTests(BaseTest):
    def test_unknown_route_returns_json_404(self):
        self.assert_error(self.client.get("/api/nope"), 404, "NOT_FOUND")

    def test_non_integer_patient_id_returns_json_404(self):
        self.assert_error(self.client.get("/api/patients/abc"), 404, "NOT_FOUND")

    def test_wrong_method_returns_json_405(self):
        self.assert_error(self.client.get("/api/patients/register"), 405, "METHOD_NOT_ALLOWED")
        self.assert_error(self.client.delete("/health"), 405, "METHOD_NOT_ALLOWED")
        self.assert_error(self.client.post("/api/patients/7"), 405, "METHOD_NOT_ALLOWED")

    def test_unexpected_exception_returns_json_500(self):
        with patch.object(app, "fetch_profile", side_effect=RuntimeError("boom")):
            response = self.client.get("/api/patients/7")
        self.assert_error(response, 500, "INTERNAL_ERROR")


class HealthTests(BaseTest):
    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"service": "patient", "status": "UP"})


class RegisterValidationTests(BaseTest):
    def post(self, **kwargs):
        with patch.object(app, "get_db_connection") as get_connection:
            response = self.client.post("/api/patients/register", **kwargs)
        get_connection.assert_not_called()
        return response

    def test_non_json_body(self):
        response = self.post(data="not json", content_type="text/plain")
        self.assert_error(response, 400, "VALIDATION_ERROR")

    def test_malformed_json_body(self):
        response = self.post(data="{bad", content_type="application/json")
        self.assert_error(response, 400, "VALIDATION_ERROR")

    def test_json_array_body(self):
        self.assert_error(self.post(json=[1, 2]), 400, "VALIDATION_ERROR")

    def test_missing_name(self):
        body = valid_registration()
        del body["name"]
        self.assert_error(self.post(json=body), 400, "VALIDATION_ERROR")

    def test_blank_name(self):
        self.assert_error(self.post(json=valid_registration(name="   ")), 400, "VALIDATION_ERROR")

    def test_non_string_name(self):
        self.assert_error(self.post(json=valid_registration(name=123)), 400, "VALIDATION_ERROR")

    def test_name_too_long(self):
        self.assert_error(self.post(json=valid_registration(name="a" * 101)), 400, "VALIDATION_ERROR")

    def test_email_without_at(self):
        self.assert_error(self.post(json=valid_registration(email="nope")), 400, "VALIDATION_ERROR")

    def test_email_too_long(self):
        email = "a" * 95 + "@x.com"
        self.assert_error(self.post(json=valid_registration(email=email)), 400, "VALIDATION_ERROR")

    def test_phone_rules(self):
        for phone in ["123", "02012345678", "0101234567", "010123456789", "0101234567a", 1012345678]:
            with self.subTest(phone=phone):
                self.assert_error(self.post(json=valid_registration(phone=phone)), 400, "VALIDATION_ERROR")

    def test_phone_rejects_non_ascii_digits(self):
        phone = "01" + "\u0661" * 9  # Arabic-Indic digit one
        self.assert_error(self.post(json=valid_registration(phone=phone)), 400, "VALIDATION_ERROR")

    def test_short_password(self):
        self.assert_error(self.post(json=valid_registration(password="12345")), 400, "VALIDATION_ERROR")

    def test_blank_plan_code(self):
        response = self.post(json=valid_registration(insurance_plan_code="   "))
        self.assert_error(response, 400, "VALIDATION_ERROR")


class RegisterServiceTests(BaseTest):
    def register(self, body=None):
        return self.client.post("/api/patients/register", json=body or valid_registration(insurance_plan_code="GOLD"))

    def test_unknown_plan_returns_400(self):
        with patch.object(app.requests, "get", return_value=MagicMock(status_code=404)), \
                patch.object(app, "get_db_connection") as get_connection:
            response = self.register()
        self.assert_error(response, 400, "VALIDATION_ERROR")
        get_connection.assert_not_called()

    def test_billing_down_returns_503(self):
        with patch.object(app.requests, "get", side_effect=requests.ConnectionError("down")), \
                patch.object(app, "get_db_connection") as get_connection:
            response = self.register()
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")
        get_connection.assert_not_called()

    def test_billing_timeout_returns_503(self):
        with patch.object(app.requests, "get", side_effect=requests.Timeout("slow")):
            self.assert_error(self.register(), 503, "SERVICE_UNAVAILABLE")

    def test_billing_unexpected_status_returns_503(self):
        with patch.object(app.requests, "get", return_value=MagicMock(status_code=500)):
            self.assert_error(self.register(), 503, "SERVICE_UNAVAILABLE")

    def test_plan_code_is_uppercased_and_billing_called_with_timeout(self):
        connection, cursor = mock_connection(lastrowid=5)
        with patch.object(app.requests, "get", return_value=MagicMock(status_code=200)) as get, \
                patch.object(app, "get_db_connection", return_value=connection):
            response = self.register(valid_registration(insurance_plan_code="gold"))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["insurance_plan_code"], "GOLD")
        self.assertIn("/api/billing/plans/GOLD", get.call_args.args[0])
        self.assertEqual(get.call_args.kwargs["timeout"], 3)
        self.assertEqual(cursor.execute.call_args.args[1][4], "GOLD")

    def test_duplicate_email_returns_409(self):
        connection, cursor = mock_connection()
        cursor.execute.side_effect = mysql.connector.IntegrityError(msg="Duplicate entry", errno=1062)
        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.post("/api/patients/register", json=valid_registration())
        self.assert_error(response, 409, "EMAIL_EXISTS")

    def test_other_integrity_error_returns_503(self):
        connection, cursor = mock_connection()
        cursor.execute.side_effect = mysql.connector.IntegrityError(msg="FK fail", errno=1452)
        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.post("/api/patients/register", json=valid_registration())
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")

    def test_database_down_returns_503(self):
        with patch.object(app, "get_db_connection", side_effect=mysql.connector.Error("db down")):
            response = self.client.post("/api/patients/register", json=valid_registration())
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")


class LoginTests(BaseTest):
    def login(self, **kwargs):
        return self.client.post("/api/patients/login", **kwargs)

    def test_non_json_body(self):
        self.assert_error(self.login(data="x", content_type="text/plain"), 400, "VALIDATION_ERROR")

    def test_missing_fields(self):
        self.assert_error(self.login(json={}), 400, "VALIDATION_ERROR")
        self.assert_error(self.login(json={"email": "a@b.com"}), 400, "VALIDATION_ERROR")
        self.assert_error(self.login(json={"email": "a@b.com", "password": ""}), 400, "VALIDATION_ERROR")
        self.assert_error(self.login(json={"email": "nope", "password": "secret1"}), 400, "VALIDATION_ERROR")

    def test_unknown_email_returns_401(self):
        connection, _ = mock_connection(fetchone=None)
        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.login(json={"email": "ghost@example.com", "password": "securepass"})
        self.assert_error(response, 401, "INVALID_CREDENTIALS")

    def test_database_down_returns_503(self):
        with patch.object(app, "get_db_connection", side_effect=mysql.connector.Error("db down")):
            response = self.login(json={"email": "a@b.com", "password": "securepass"})
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")


class ProfileTests(BaseTest):
    def test_profile_returns_200_without_password_hash(self):
        connection, _ = mock_connection(fetchone=dict(PROFILE))
        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.get("/api/patients/7")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), PROFILE)
        self.assertNotIn("password_hash", response.get_json())

    def test_unknown_patient_returns_404(self):
        connection, _ = mock_connection(fetchone=None)
        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.get("/api/patients/999")
        self.assert_error(response, 404, "NOT_FOUND")

    def test_database_down_returns_503(self):
        with patch.object(app, "get_db_connection", side_effect=mysql.connector.Error("db down")):
            response = self.client.get("/api/patients/7")
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")


class VisitsTests(BaseTest):
    def test_visit_increments_and_returns_profile(self):
        connection, cursor = mock_connection(fetchone=dict(PROFILE), rowcount=1)
        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.put("/api/patients/7/visits")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["patient_id"], 7)
        connection.commit.assert_called()
        sql, params = cursor.execute.call_args_list[0].args
        self.assertIn("completed_visits + 1", sql)
        self.assertEqual(params, (7,))

    def test_unknown_patient_returns_404(self):
        connection, _ = mock_connection(rowcount=0)
        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.put("/api/patients/999/visits")
        self.assert_error(response, 404, "NOT_FOUND")

    def test_database_down_returns_503(self):
        with patch.object(app, "get_db_connection", side_effect=mysql.connector.Error("db down")):
            response = self.client.put("/api/patients/7/visits")
        self.assert_error(response, 503, "SERVICE_UNAVAILABLE")


if __name__ == "__main__":
    unittest.main()

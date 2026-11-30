import unittest
from unittest.mock import MagicMock, patch

from werkzeug.security import check_password_hash, generate_password_hash

import app


class PatientAuthTests(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()

    def test_registration_rejects_invalid_phone_without_database_access(self):
        with patch.object(app, "get_db_connection") as get_connection:
            response = self.client.post(
                "/api/patients/register",
                json={
                    "name": "Test Patient",
                    "email": "patient@example.com",
                    "phone": "123",
                    "password": "securepass",
                },
            )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error"]["code"], "VALIDATION_ERROR")
        get_connection.assert_not_called()

    def test_registration_hashes_password_and_returns_created_patient(self):
        cursor = MagicMock()
        cursor.lastrowid = 42
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.post(
                "/api/patients/register",
                json={
                    "name": "Test Patient",
                    "email": "patient@example.com",
                    "phone": "01012345678",
                    "password": "securepass",
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["patient_id"], 42)
        self.assertNotIn("password_hash", response.get_json())
        stored_hash = cursor.execute.call_args.args[1][3]
        self.assertTrue(check_password_hash(stored_hash, "securepass"))
        connection.commit.assert_called_once()

    def test_login_returns_patient_id_and_name_without_password_hash(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "patient_id": 42,
            "name": "Test Patient",
            "password_hash": generate_password_hash("securepass"),
        }
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.post(
                "/api/patients/login",
                json={"email": "patient@example.com", "password": "securepass"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"patient_id": 42, "name": "Test Patient"},
        )

    def test_login_rejects_wrong_password(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "patient_id": 42,
            "name": "Test Patient",
            "password_hash": generate_password_hash("securepass"),
        }
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.post(
                "/api/patients/login",
                json={"email": "patient@example.com", "password": "wrongpass"},
            )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.get_json()["error"]["code"], "INVALID_CREDENTIALS")


if __name__ == "__main__":
    unittest.main()

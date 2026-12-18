import unittest
from unittest.mock import Mock, patch

import app


class PatientHistory(unittest.TestCase):
    @patch.object(app, "fetch_profile", return_value={"patient_id": 7})
    def test_history(self, profile):
        with patch.object(app.requests, "get", return_value=Mock(status_code=200)) as get:
            get.return_value.json.return_value = [{"appointment_id": 4}]
            result = app.app.test_client().get("/api/patients/7/appointments")
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json["appointments"][0]["appointment_id"], 4)
            get.assert_called_once_with(app.config.APPOINTMENT_SERVICE_URL + "/api/appointments",
                                        params={"patient_id": 7}, timeout=3)

    @patch.object(app, "fetch_profile", return_value={"patient_id": 7})
    def test_dependency_timeout(self, profile):
        with patch.object(app.requests, "get", side_effect=app.requests.Timeout()):
            result = app.app.test_client().get("/api/patients/7/appointments")
            self.assertEqual(result.status_code, 503)
            self.assertEqual(result.json["error"]["code"], "SERVICE_UNAVAILABLE")

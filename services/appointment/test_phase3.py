import unittest
from unittest.mock import Mock, patch

import app


class CompensationTests(unittest.TestCase):
    def test_invoice_failure(self):
        for reserve_code in (200, 409, 503):
            with self.subTest(reserve_code=reserve_code), \
                    patch.object(app, "load_confirmed", return_value=({"slot_id": 3}, None)), \
                    patch.object(app, "change_status", return_value=True), \
                    patch.object(app, "set_status", return_value=True) as restore, \
                    patch.object(app, "call_service", side_effect=[
                        Mock(status_code=200), None, Mock(status_code=reserve_code)]):
                result = app.app.test_client().put("/api/appointments/1/cancel")
                self.assertEqual(result.status_code, 503)
                if reserve_code == 200:
                    restore.assert_called_once_with(1, "CONFIRMED")
                else:
                    restore.assert_not_called()
                    self.assertIn("contact the clinic", result.json["error"]["message"])

    def test_bad_dashboard_date(self):
        response = app.app.test_client().get("/api/appointments?doctor_id=1&date=2026-02-30")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json["error"]["code"], "VALIDATION_ERROR")

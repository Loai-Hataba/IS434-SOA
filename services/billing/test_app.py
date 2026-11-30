import unittest
from unittest.mock import MagicMock, patch
from decimal import Decimal

import app


class BillingPlanTests(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()

    def test_returns_plan_from_database(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "plan_code": "BASIC",
            "plan_name": "Basic Health",
            "coverage_percent": Decimal("50.00"),
            "max_coverage": Decimal("200.00"),
        }
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.get("/api/billing/plans/BASIC")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["plan_code"], "BASIC")
        self.assertEqual(response.get_json()["coverage_percent"], 50.0)

    def test_returns_not_found_for_unknown_plan(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = None
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch.object(app, "get_db_connection", return_value=connection):
            response = self.client.get("/api/billing/plans/UNKNOWN")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["error"]["code"], "NOT_FOUND")


if __name__ == "__main__":
    unittest.main()

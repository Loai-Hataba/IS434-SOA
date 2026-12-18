import unittest
from unittest.mock import Mock, patch

import app


class Team16Pricing(unittest.TestCase):
    def test_loyalty_before_insurance(self):
        for visits, expected in [(3, 156), (4, 144)]:
            patient = {"completed_visits": visits, "insurance_plan_code": "GOLD"}
            doctor = {"consultation_fee": 600}
            plan = {"coverage_percent": 80, "max_coverage": 500}
            with self.subTest(visits=visits), \
                    patch.object(app, "call_service", side_effect=[(doctor, None), (patient, None)]), \
                    patch.object(app, "find_plan", return_value=(plan, None)):
                price, error = app.calculate_price(1, 1)
                self.assertIsNone(error)
                self.assertEqual(price["total"], expected)

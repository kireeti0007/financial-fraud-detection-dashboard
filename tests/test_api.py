import unittest
import base64
import json
from pathlib import Path
import sys
from unittest.mock import patch

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))
from app import app

class TestFraudAPIEndpoints(unittest.TestCase):

    def setUp(self):
        self.client = app.test_client()

    def test_demo_password_protects_pages_and_apis(self):
        password = "test-demo-password"
        credentials = base64.b64encode(f"demo:{password}".encode()).decode()

        with patch.dict(app.config, {"DEMO_PASSWORD": password}):
            unauthorized = self.client.get("/")
            self.assertEqual(unauthorized.status_code, 401)
            self.assertIn("WWW-Authenticate", unauthorized.headers)

            authorized = self.client.get(
                "/api/stats",
                headers={"Authorization": f"Basic {credentials}"},
            )
            self.assertEqual(authorized.status_code, 200)

    def test_api_stats(self):
        res = self.client.get("/api/stats")
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertIn("total_transactions", data)
        self.assertIn("fraudulent_transactions", data)
        self.assertIn("legitimate_transactions", data)
        self.assertIn("average_latency_ms", data)
        self.assertIn("active_model", data)

    def test_api_predict_valid(self):
        payload = {
            "step": 14,
            "type": "PAYMENT",
            "amount": 42.50,
            "nameOrig": "C1948201",
            "oldbalanceOrg": 2450.00,
            "newbalanceOrig": 2407.50,
            "nameDest": "M9283741",
            "oldbalanceDest": 0.0,
            "newbalanceDest": 0.0
        }
        res = self.client.post("/api/predict", json=payload)
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data["success"])
        self.assertIn("transaction_id", data)
        self.assertIn("risk_score", data)
        self.assertIn("risk_tier", data)
        self.assertIn("explanation", data)

    def test_api_predict_invalid_data(self):
        # Missing required amount and type
        bad_payload = {"step": 1}
        res = self.client.post("/api/predict", json=bad_payload)
        self.assertEqual(res.status_code, 400)
        data = json.loads(res.data)
        self.assertFalse(data["success"])

    def test_api_transactions_pagination(self):
        res = self.client.get("/api/transactions?page=1&limit=5")
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertIn("transactions", data)
        self.assertIn("total_records", data)
        self.assertLessEqual(len(data["transactions"]), 5)

    def test_api_model_comparison(self):
        res = self.client.get("/api/model-comparison")
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data["success"])
        self.assertIn("models", data)
        self.assertIn("XGBoost", data["models"])
        self.assertIn("Random Forest", data["models"])

    def test_api_sample_inputs(self):
        res = self.client.get("/api/sample-inputs")
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertTrue(data["success"])
        self.assertGreater(len(data["samples"]), 0)

if __name__ == "__main__":
    unittest.main()

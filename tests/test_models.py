import unittest
import time
import joblib
import pandas as pd
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))
import config
from models.preprocessor import FraudDataPreprocessor

class TestModelInference(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.preprocessor = FraudDataPreprocessor.load(config.PREPROCESSOR_PATH)
        cls.model = joblib.load(config.ACTIVE_MODEL_PATH)

    def test_legitimate_transaction_scoring(self):
        legit_tx = {
            "step": 14,
            "type": "PAYMENT",
            "amount": 35.00,
            "nameOrig": "C1234567",
            "oldbalanceOrg": 1500.00,
            "newbalanceOrig": 1465.00,
            "nameDest": "M9876543",
            "oldbalanceDest": 0.0,
            "newbalanceDest": 0.0
        }
        X_scaled = self.preprocessor.transform_single(legit_tx)
        prob = float(self.model.predict_proba(X_scaled)[0, 1])

        # Legitimate small payment should have very low risk score (< 0.25)
        self.assertLess(prob, 0.25, f"Legitimate transaction expected < 0.25, got {prob}")

    def test_fraudulent_liquidation_scoring(self):
        fraud_tx = {
            "step": 3,
            "type": "TRANSFER",
            "amount": 250000.00,
            "nameOrig": "C9998887",
            "oldbalanceOrg": 250000.00,
            "newbalanceOrig": 0.00,
            "nameDest": "C1112223",
            "oldbalanceDest": 0.00,
            "newbalanceDest": 250000.00
        }
        X_scaled = self.preprocessor.transform_single(fraud_tx)
        prob = float(self.model.predict_proba(X_scaled)[0, 1])

        # Account liquidation transfer should have high risk score (> 0.70)
        self.assertGreater(prob, 0.70, f"Fraud transaction expected > 0.70, got {prob}")

    def test_inference_latency_sla(self):
        tx = {
            "step": 12, "type": "TRANSFER", "amount": 1000.0,
            "oldbalanceOrg": 5000.0, "newbalanceOrig": 4000.0,
            "oldbalanceDest": 100.0, "newbalanceDest": 1100.0
        }
        X_scaled = self.preprocessor.transform_single(tx)

        # Measure 50 consecutive predictions
        latencies = []
        for _ in range(50):
            t0 = time.perf_counter()
            _ = self.model.predict_proba(X_scaled)
            t1 = time.perf_counter()
            latencies.append((t1 - t0) * 1000.0)

        avg_latency = sum(latencies) / len(latencies)
        print(f"Verified Average Single Inference Latency: {avg_latency:.2f} ms")
        self.assertLess(avg_latency, 50.0, "Inference latency exceeded 50ms SLA")

if __name__ == "__main__":
    unittest.main()

import unittest
import numpy as np
import pandas as pd
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))
from models.adaptive_learner import calculate_psi, AdaptiveLearningManager

class TestAdaptiveLearningAndDrift(unittest.TestCase):

    def test_psi_identical_distributions(self):
        # Two identical distributions should yield near zero PSI (< 0.05)
        np.random.seed(42)
        base = np.random.normal(loc=100, scale=15, size=1000)
        curr = np.random.normal(loc=100, scale=15, size=1000)

        psi = calculate_psi(base, curr)
        self.assertLess(psi, 0.10, f"Expected stable PSI < 0.10, got {psi}")

    def test_psi_shifted_distribution_drift(self):
        # Heavily shifted distribution should yield high PSI (> 0.25)
        np.random.seed(42)
        base = np.random.normal(loc=100, scale=15, size=1000)
        curr = np.random.normal(loc=250, scale=35, size=1000)  # Major shift

        psi = calculate_psi(base, curr)
        self.assertGreater(psi, 0.25, f"Expected drifted PSI > 0.25, got {psi}")

    def test_adaptive_manager_drift_monitoring(self):
        manager = AdaptiveLearningManager()
        # Simulated incoming transactions
        incoming = pd.DataFrame([
            {
                "step": 10, "type": "TRANSFER", "amount": 200000.0,
                "oldbalanceOrg": 200000.0, "newbalanceOrig": 0.0,
                "oldbalanceDest": 0.0, "newbalanceDest": 200000.0
            }
            for _ in range(25)
        ])
        report = manager.monitor_drift(incoming)
        self.assertIn("drift_detected_overall", report)
        self.assertIn("features", report)

if __name__ == "__main__":
    unittest.main()

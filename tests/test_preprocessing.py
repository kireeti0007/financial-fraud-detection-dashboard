import unittest
import pandas as pd
import numpy as np
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))
import config
from models.preprocessor import FraudDataPreprocessor

class TestFraudDataPreprocessor(unittest.TestCase):

    def setUp(self):
        self.preprocessor = FraudDataPreprocessor()
        self.sample_df = pd.DataFrame([{
            "step": 14,
            "type": "TRANSFER",
            "amount": 250000.0,
            "oldbalanceOrg": 250000.0,
            "newbalanceOrig": 0.0,
            "oldbalanceDest": 0.0,
            "newbalanceDest": 250000.0,
            "isFraud": 1
        }, {
            "step": 10,
            "type": "PAYMENT",
            "amount": 50.0,
            "oldbalanceOrg": 1000.0,
            "newbalanceOrig": 950.0,
            "oldbalanceDest": 0.0,
            "newbalanceDest": 0.0,
            "isFraud": 0
        }])

    def test_validation_success(self):
        valid, msg = self.preprocessor.validate_dataframe(self.sample_df)
        self.assertTrue(valid)

    def test_validation_missing_columns(self):
        bad_df = pd.DataFrame([{"step": 1, "amount": 100.0}])
        valid, msg = self.preprocessor.validate_dataframe(bad_df)
        self.assertFalse(valid)
        self.assertIn("Missing required columns", msg)

    def test_feature_engineering_calculations(self):
        eng = self.preprocessor.engineer_features(self.sample_df)
        self.assertIn("errorBalanceOrig", eng.columns)
        self.assertIn("balanceOrigRatio", eng.columns)
        self.assertIn("hourOfDay", eng.columns)
        self.assertIn("type_TRANSFER", eng.columns)
        self.assertIn("type_PAYMENT", eng.columns)

        # Check ratio calculation: 250000 / (250000 + 1e-5) ~ 1.0
        self.assertAlmostEqual(eng["balanceOrigRatio"].iloc[0], 1.0, places=3)
        # Check hour: 14 % 24 = 14
        self.assertEqual(eng["hourOfDay"].iloc[0], 14)

    def test_single_transaction_validation(self):
        valid_tx = {
            "step": 5, "type": "PAYMENT", "amount": 12.0,
            "oldbalanceOrg": 100.0, "newbalanceOrig": 88.0,
            "oldbalanceDest": 0.0, "newbalanceDest": 0.0
        }
        valid, msg = self.preprocessor.validate_single_transaction(valid_tx)
        self.assertTrue(valid)

        invalid_tx = {
            "step": -1, "type": "UNKNOWN_TYPE", "amount": -100.0,
            "oldbalanceOrg": 100.0, "newbalanceOrig": 88.0,
            "oldbalanceDest": 0.0, "newbalanceDest": 0.0
        }
        valid, msg = self.preprocessor.validate_single_transaction(invalid_tx)
        self.assertFalse(valid)

    def test_fit_transform_scaling(self):
        X_scaled = self.preprocessor.fit_transform(self.sample_df)
        self.assertEqual(len(X_scaled), 2)
        self.assertTrue(self.preprocessor.is_fitted)

if __name__ == "__main__":
    unittest.main()

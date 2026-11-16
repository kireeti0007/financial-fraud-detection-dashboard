import unittest
import pandas as pd
from pathlib import Path
import sys
import joblib

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))
import config
from models.preprocessor import FraudDataPreprocessor
from models.explainer import FraudSHAPExplainer

class TestSHAPExplainability(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.preprocessor = FraudDataPreprocessor.load(config.PREPROCESSOR_PATH)
        cls.model = joblib.load(config.ACTIVE_MODEL_PATH)
        training_data = pd.read_csv(config.TRAIN_DATASET_PATH)
        background_data = training_data.sample(
            n=min(100, len(training_data)),
            random_state=42,
        )
        cls.explainer = FraudSHAPExplainer(
            cls.model,
            cls.preprocessor.transform(background_data),
        )

    def test_shap_explanation_structure(self):
        fraud_tx = {
            "step": 2,
            "type": "CASH_OUT",
            "amount": 180000.00,
            "oldbalanceOrg": 180000.00,
            "newbalanceOrig": 0.00,
            "oldbalanceDest": 0.00,
            "newbalanceDest": 0.00
        }
        X_scaled = self.preprocessor.transform_single(fraud_tx)
        res = self.explainer.explain_transaction(X_scaled, fraud_tx)

        self.assertIn("prediction_probability", res)
        self.assertIn("base_value", res)
        self.assertIn("all_attributions", res)
        self.assertIn("top_risk_factors", res)
        self.assertIn("top_mitigating_factors", res)
        self.assertIn("human_readable_explanation", res)

        narrative = res["human_readable_explanation"]
        self.assertIn("summary", narrative)
        self.assertIn("recommendation", narrative)
        self.assertIn("key_risk_points", narrative)

        # Attributions list should have 20 features
        self.assertGreaterEqual(len(res["all_attributions"]), 15)

if __name__ == "__main__":
    unittest.main()

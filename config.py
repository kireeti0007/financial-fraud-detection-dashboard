import os
from pathlib import Path

# Base Paths
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = Path(os.environ.get("FRAUD_UPLOAD_DIR", DATA_DIR / "uploads"))
MODELS_DIR = BASE_DIR / "models"
ARTIFACTS_DIR = MODELS_DIR / "artifacts"
DATABASE_PATH = Path(os.environ.get("FRAUD_DATABASE_PATH", BASE_DIR / "fraud_detection.db"))

# Ensure directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

# Dataset Paths
TRAIN_DATASET_PATH = DATA_DIR / "transactions_train.csv"
TEST_DATASET_PATH = DATA_DIR / "transactions_test.csv"
SAMPLE_INPUTS_PATH = DATA_DIR / "test_sample_inputs.json"

# Active Model Artifacts
ACTIVE_MODEL_PATH = ARTIFACTS_DIR / "active_model.joblib"
PREPROCESSOR_PATH = ARTIFACTS_DIR / "preprocessor.joblib"
SHAP_EXPLAINER_PATH = ARTIFACTS_DIR / "shap_explainer.joblib"
METADATA_PATH = ARTIFACTS_DIR / "model_metadata.json"
ALL_METRICS_PATH = ARTIFACTS_DIR / "all_models_metrics.json"

# Risk Thresholds
RISK_TIERS = {
    "LOW": {"min": 0.0, "max": 0.25, "action": "ALLOW", "badge": "success"},
    "MEDIUM": {"min": 0.25, "max": 0.60, "action": "STEP_UP_AUTH", "badge": "warning"},
    "HIGH": {"min": 0.60, "max": 0.85, "action": "MANUAL_REVIEW", "badge": "orange"},
    "CRITICAL": {"min": 0.85, "max": 1.0, "action": "BLOCK_IMMEDIATE", "badge": "danger"}
}

# Adaptive Learning & Concept Drift Parameters
DRIFT_CONFIG = {
    "psi_moderate_threshold": 0.10,
    "psi_significant_threshold": 0.25,
    "ks_significance_level": 0.05,
    "min_retrain_samples": 20,
    "performance_regression_tolerance": 0.03
}

# Transaction Types
SUPPORTED_TRANSACTION_TYPES = ["TRANSFER", "CASH_OUT", "PAYMENT", "CASH_IN", "DEBIT"]

# Flask App Configuration
SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "adaptive-xai-fraud-detection-secret-2026")
DEMO_PASSWORD = os.environ.get("FRAUD_DEMO_PASSWORD")
MAX_CONTENT_LENGTH = 32 * 1024 * 1024  # 32 MB max upload
DEBUG = False
PORT = int(os.environ.get("PORT", "5000"))

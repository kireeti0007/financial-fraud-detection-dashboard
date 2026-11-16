import json
import time
import os
os.environ["LOKY_MAX_CPU_COUNT"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
import pandas as pd
from scipy.stats import ks_2samp
import joblib
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))
import config
from models.preprocessor import FraudDataPreprocessor
from models.trainer import evaluate_model_comprehensive

def calculate_psi(expected: np.ndarray, actual: np.ndarray, num_buckets: int = 10) -> float:
    """
    Calculates the Population Stability Index (PSI) between baseline and incoming feature distributions.
    PSI < 0.1: No significant change (stable).
    0.1 <= PSI < 0.25: Moderate change / mild drift.
    PSI >= 0.25: Significant concept / distribution drift requiring model adaptation.
    """
    if len(expected) == 0 or len(actual) == 0:
        return 0.0

    # Create bucket percentiles from expected (baseline) data
    percentiles = np.linspace(0, 100, num_buckets + 1)
    bucket_edges = np.percentile(expected, percentiles)
    bucket_edges[0] = -np.inf
    bucket_edges[-1] = np.inf

    # Ensure unique edges
    bucket_edges = np.unique(bucket_edges)
    if len(bucket_edges) < 3:
        return 0.0

    # Calculate frequencies in buckets
    expected_counts, _ = np.histogram(expected, bins=bucket_edges)
    actual_counts, _ = np.histogram(actual, bins=bucket_edges)

    # Convert to proportions with small epsilon to prevent zero division
    eps = 1e-4
    expected_pct = (expected_counts + eps) / (np.sum(expected_counts) + eps * len(expected_counts))
    actual_pct = (actual_counts + eps) / (np.sum(actual_counts) + eps * len(actual_counts))

    # Calculate PSI
    psi_val = np.sum((actual_pct - expected_pct) * np.log(actual_pct / expected_pct))
    return float(np.round(psi_val, 4))

class AdaptiveLearningManager:
    """
    Manages concept drift detection, transaction pattern monitoring,
    feedback data collection, and controlled adaptive model retraining.
    """

    def __init__(self, db_manager=None):
        self.db_manager = db_manager
        self.baseline_data = None
        self._load_baseline()

    def _load_baseline(self):
        """
        Loads baseline distribution from training dataset.
        """
        if config.TRAIN_DATASET_PATH.exists():
            self.baseline_data = pd.read_csv(config.TRAIN_DATASET_PATH)

    def monitor_drift(self, incoming_transactions_df: pd.DataFrame) -> dict:
        """
        Analyzes incoming transactions for statistical distribution shifts
        using Kolmogorov-Smirnov test and Population Stability Index (PSI).
        """
        if self.baseline_data is None:
            self._load_baseline()

        if self.baseline_data is None or incoming_transactions_df.empty:
            return {"status": "INSUFFICIENT_DATA", "features_analyzed": {}}

        results = {}
        drift_detected_overall = False

        monitored_features = ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]

        for feat in monitored_features:
            if feat in self.baseline_data.columns and feat in incoming_transactions_df.columns:
                base_vals = self.baseline_data[feat].dropna().values
                curr_vals = incoming_transactions_df[feat].dropna().values

                if len(curr_vals) < 5:
                    continue

                # 1. Kolmogorov-Smirnov 2-sample test
                ks_stat, ks_pvalue = ks_2samp(base_vals, curr_vals)

                # 2. Population Stability Index (PSI)
                psi_val = calculate_psi(base_vals, curr_vals)

                is_drift = (psi_val >= config.DRIFT_CONFIG["psi_moderate_threshold"]) or (ks_pvalue < config.DRIFT_CONFIG["ks_significance_level"])
                if is_drift:
                    drift_detected_overall = True

                results[feat] = {
                    "psi_score": psi_val,
                    "ks_statistic": round(float(ks_stat), 4),
                    "ks_pvalue": round(float(ks_pvalue), 6),
                    "baseline_mean": round(float(np.mean(base_vals)), 2),
                    "current_mean": round(float(np.mean(curr_vals)), 2),
                    "drift_level": "SIGNIFICANT" if psi_val >= 0.25 else ("MODERATE" if psi_val >= 0.10 else "STABLE"),
                    "drift_detected": bool(is_drift)
                }

        # Check transaction type distribution shift
        base_type_dist = self.baseline_data["type"].value_counts(normalize=True).to_dict()
        curr_type_dist = incoming_transactions_df["type"].value_counts(normalize=True).to_dict()

        return {
            "drift_detected_overall": drift_detected_overall,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "num_incoming_samples": len(incoming_transactions_df),
            "features": results,
            "type_distribution_shift": {
                t: {
                    "baseline": round(base_type_dist.get(t, 0.0), 3),
                    "current": round(curr_type_dist.get(t, 0.0), 3)
                } for t in config.SUPPORTED_TRANSACTION_TYPES
            }
        }

    def trigger_adaptive_retraining(self, verified_feedback_df: pd.DataFrame) -> dict:
        """
        Executes controlled model retraining using verified labelled feedback data.
        Ensures:
        1. Only verified ground truth data is used (never automated pseudo-labels).
        2. Candidate model is thoroughly evaluated against standard holdout test benchmark.
        3. Model version is incremented and promoted ONLY if no regression occurred.
        """
        print(f"Adaptive Retraining invoked with {len(verified_feedback_df)} newly labelled transactions.")

        if len(verified_feedback_df) < config.DRIFT_CONFIG["min_retrain_samples"]:
            return {
                "success": False,
                "reason": f"Insufficient verified samples. Need at least {config.DRIFT_CONFIG['min_retrain_samples']}, got {len(verified_feedback_df)}."
            }

        # Load existing active model and metadata
        with open(config.METADATA_PATH, "r") as f:
            metadata = json.load(f)

        current_version = metadata.get("version", "1.0")
        current_f1 = metadata.get("metrics", {}).get("f1_score", 0.0)

        # 1. Combine baseline training data with verified feedback
        base_train_df = pd.read_csv(config.TRAIN_DATASET_PATH)

        # Format feedback dataframe to match training schema
        verified_clean = verified_feedback_df[[
            "step", "type", "amount", "nameOrig", "oldbalanceOrg", "newbalanceOrig",
            "nameDest", "oldbalanceDest", "newbalanceDest", "isFraud", "isFlaggedFraud"
        ]].copy()

        augmented_train_df = pd.concat([base_train_df, verified_clean], ignore_index=True)

        # 2. Preprocess augmented data
        preprocessor = FraudDataPreprocessor()
        X_train_scaled = preprocessor.fit_transform(augmented_train_df)
        y_train = augmented_train_df["isFraud"]

        # Resample with SMOTE
        X_train_resampled, y_train_resampled = preprocessor.handle_imbalance(X_train_scaled, y_train)

        # 3. Train Candidate Model (XGBoost)
        from xgboost import XGBClassifier
        candidate_model = XGBClassifier(
            n_estimators=130,
            max_depth=6,
            learning_rate=0.08,
            subsample=0.85,
            colsample_bytree=0.85,
            scale_pos_weight=5.0,
            eval_metric="logloss",
            random_state=42,
            n_jobs=1
        )

        candidate_model.fit(X_train_resampled, y_train_resampled)

        # 4. Evaluate on Standard Test Benchmark
        test_df = pd.read_csv(config.TEST_DATASET_PATH)
        X_test_scaled = preprocessor.transform(test_df)
        y_test = test_df["isFraud"]

        new_eval = evaluate_model_comprehensive(candidate_model, X_test_scaled, y_test, "XGBoost Adaptive")

        # 5. Safety Regression Check
        f1_diff = new_eval["f1_score"] - current_f1
        tolerance = -config.DRIFT_CONFIG["performance_regression_tolerance"]

        if f1_diff < tolerance:
            print(f"Candidate model rejected: F1 score regressed by {f1_diff:.4f} (tolerance: {tolerance})")
            return {
                "success": False,
                "reason": f"Performance regression detected. New F1: {new_eval['f1_score']:.4f} vs Current F1: {current_f1:.4f}",
                "metrics_candidate": new_eval
            }

        # 6. Model Approved: Promote and Version
        version_parts = current_version.split(".")
        new_version = f"{version_parts[0]}.{int(version_parts[1]) + 1}"

        # Persist new model and update preprocessor + explainer
        versioned_model_path = config.ARTIFACTS_DIR / f"xgboost_fraud_v{new_version}.joblib"
        joblib.dump(candidate_model, versioned_model_path)
        joblib.dump(candidate_model, config.ACTIVE_MODEL_PATH)
        preprocessor.save(config.PREPROCESSOR_PATH)

        # Update SHAP Explainer with updated background data
        from models.explainer import FraudSHAPExplainer
        explainer = FraudSHAPExplainer(candidate_model, X_train_scaled)
        explainer.save(config.SHAP_EXPLAINER_PATH)

        # Update metadata
        new_metadata = {
            "version": new_version,
            "active_model_name": f"XGBoost Adaptive (v{new_version})",
            "trained_timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "training_samples": len(augmented_train_df),
            "new_samples_added": len(verified_clean),
            "test_samples": len(test_df),
            "features": preprocessor.feature_names,
            "metrics": new_eval,
            "previous_f1": current_f1,
            "f1_improvement": round(f1_diff, 4)
        }

        with open(config.METADATA_PATH, "w") as f:
            json.dump(new_metadata, f, indent=4)

        print(f"Adaptive model v{new_version} promoted successfully! New F1: {new_eval['f1_score']:.4f}")

        return {
            "success": True,
            "version_from": current_version,
            "version_to": new_version,
            "new_samples_added": len(verified_clean),
            "f1_before": current_f1,
            "f1_after": new_eval["f1_score"],
            "metrics": new_eval
        }

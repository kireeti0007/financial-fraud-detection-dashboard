import json
import time
import os
os.environ["LOKY_MAX_CPU_COUNT"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import psutil
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from xgboost import XGBClassifier
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, average_precision_score, confusion_matrix,
    roc_curve, precision_recall_curve
)
import joblib
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))
import config
from models.preprocessor import FraudDataPreprocessor

def measure_system_resources():
    process = psutil.Process(os.getpid())
    return process.memory_info().rss / (1024 * 1024)  # in MB

def evaluate_model_comprehensive(model, X_test, y_test, model_name: str, is_unsupervised: bool = False):
    """
    Evaluates ML model across classification accuracy, imbalanced metrics,
    inference latency, and memory consumption.
    """
    # 1. Benchmark Single Inference Latency over 150 samples
    test_subset = X_test.iloc[:150]
    latencies = []

    mem_before = measure_system_resources()

    for idx in range(len(test_subset)):
        row = test_subset.iloc[[idx]]
        t0 = time.perf_counter()
        if is_unsupervised:
            _ = model.predict(row)
        else:
            _ = model.predict_proba(row)
        t1 = time.perf_counter()
        latencies.append((t1 - t0) * 1000.0)  # ms

    mem_after = measure_system_resources()
    memory_consumed_mb = max(0.01, round(mem_after - mem_before, 3))
    avg_latency_ms = round(float(np.mean(latencies)), 3)
    p95_latency_ms = round(float(np.percentile(latencies, 95)), 3)

    # 2. Compute Predictions & Probabilities on full test set
    if is_unsupervised:
        # Isolation Forest: -1 is anomaly (fraud), 1 is normal (legit)
        raw_preds = model.predict(X_test)
        y_pred = np.where(raw_preds == -1, 1, 0)
        # Decision function gives anomaly score (lower means more anomalous)
        raw_scores = model.decision_function(X_test)
        # Normalize scores to 0-1 probability-like range
        y_prob = 1.0 - (raw_scores - raw_scores.min()) / (raw_scores.max() - raw_scores.min() + 1e-5)
    else:
        y_pred = model.predict(X_test)
        y_prob = model.predict_proba(X_test)[:, 1]

    # 3. Standard & Imbalance-Specific Metrics
    acc = float(accuracy_score(y_test, y_pred))
    prec = float(precision_score(y_test, y_pred, zero_division=0))
    rec = float(recall_score(y_test, y_pred, zero_division=0))
    f1 = float(f1_score(y_test, y_pred, zero_division=0))

    try:
        roc_auc = float(roc_auc_score(y_test, y_prob))
    except Exception:
        roc_auc = 0.5

    try:
        pr_auc = float(average_precision_score(y_test, y_prob))
    except Exception:
        pr_auc = float(y_test.mean())

    cm = confusion_matrix(y_test, y_pred)
    tn, fp, fn, tp = cm.ravel()
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0

    # 4. Generate ROC & PR curve points for frontend visual charts
    fpr_arr, tpr_arr, _ = roc_curve(y_test, y_prob)
    prec_arr, rec_arr, _ = precision_recall_curve(y_test, y_prob)

    # Subsample curves to ~25 points for efficient JSON serialization and UI rendering
    subsample_idx_roc = np.linspace(0, len(fpr_arr) - 1, min(25, len(fpr_arr)), dtype=int)
    subsample_idx_pr = np.linspace(0, len(prec_arr) - 1, min(25, len(prec_arr)), dtype=int)

    roc_curve_data = [{"fpr": round(float(fpr_arr[i]), 4), "tpr": round(float(tpr_arr[i]), 4)} for i in subsample_idx_roc]
    pr_curve_data = [{"recall": round(float(rec_arr[i]), 4), "precision": round(float(prec_arr[i]), 4)} for i in subsample_idx_pr]

    return {
        "model_name": model_name,
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1_score": round(f1, 4),
        "roc_auc": round(roc_auc, 4),
        "pr_auc": round(pr_auc, 4),
        "false_positive_rate": round(fpr, 4),
        "confusion_matrix": {
            "tn": int(tn),
            "fp": int(fp),
            "fn": int(fn),
            "tp": int(tp)
        },
        "latency_ms": avg_latency_ms,
        "latency_p95_ms": p95_latency_ms,
        "memory_mb": memory_consumed_mb,
        "roc_curve": roc_curve_data,
        "pr_curve": pr_curve_data
    }

def train_and_compare_all_models(apply_smote: bool = True):
    """
    Trains Logistic Regression, Random Forest, XGBoost, and Isolation Forest.
    Evaluates each model, saves performance metrics, and establishes the production model.
    """
    print("=" * 70)
    print("STARTING FINANCIAL FRAUD DETECTION MODEL TRAINING & BENCHMARKING")
    print("=" * 70)

    # 1. Load Data
    train_df = pd.read_csv(config.TRAIN_DATASET_PATH)
    test_df = pd.read_csv(config.TEST_DATASET_PATH)

    y_train = train_df["isFraud"]
    y_test = test_df["isFraud"]

    # 2. Preprocess & Scale
    preprocessor = FraudDataPreprocessor()
    X_train_scaled = preprocessor.fit_transform(train_df)
    X_test_scaled = preprocessor.transform(test_df)
    preprocessor.save(config.PREPROCESSOR_PATH)

    # 3. Handle Imbalance if requested
    if apply_smote:
        X_train_final, y_train_final = preprocessor.handle_imbalance(X_train_scaled, y_train)
    else:
        X_train_final, y_train_final = X_train_scaled, y_train

    # 4. Define Candidate Models
    models = {
        "Logistic Regression": LogisticRegression(
            max_iter=1000,
            C=1.0,
            class_weight="balanced",
            random_state=42
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=100,
            max_depth=12,
            min_samples_split=5,
            class_weight="balanced",
            random_state=42,
            n_jobs=1
        ),
        "XGBoost": XGBClassifier(
            n_estimators=120,
            max_depth=6,
            learning_rate=0.08,
            subsample=0.85,
            colsample_bytree=0.85,
            scale_pos_weight=5.0,  # Penalize false negatives on imbalanced fraud
            eval_metric="logloss",
            random_state=42,
            n_jobs=1
        ),
        "Isolation Forest": IsolationForest(
            n_estimators=100,
            contamination=0.015,
            random_state=42,
            n_jobs=1
        )
    }

    metrics_results = {}
    fitted_models = {}

    for name, model in models.items():
        print(f"\n---> Training {name}...")
        t_start = time.time()
        is_unsup = (name == "Isolation Forest")

        if is_unsup:
            # Isolation forest is unsupervised
            model.fit(X_train_scaled)
        else:
            model.fit(X_train_final, y_train_final)

        train_time = round(time.time() - t_start, 2)
        print(f"     Trained in {train_time} seconds.")

        # Comprehensive Evaluation
        res = evaluate_model_comprehensive(model, X_test_scaled, y_test, name, is_unsupervised=is_unsup)
        res["training_time_s"] = train_time
        metrics_results[name] = res
        fitted_models[name] = model

        print(f"     Metrics for {name}:")
        print(f"       Accuracy:  {res['accuracy'] * 100:.2f}% | Precision: {res['precision'] * 100:.2f}% | Recall: {res['recall'] * 100:.2f}%")
        print(f"       F1-Score:  {res['f1_score']:.4f} | ROC-AUC: {res['roc_auc']:.4f} | PR-AUC: {res['pr_auc']:.4f}")
        print(f"       FPR:       {res['false_positive_rate'] * 100:.2f}% | Latency: {res['latency_ms']:.2f} ms")

    # 5. Persist Individual Candidate Models
    joblib.dump(fitted_models["Logistic Regression"], config.ARTIFACTS_DIR / "logistic_regression_fraud_v1.0.joblib")
    joblib.dump(fitted_models["Random Forest"], config.ARTIFACTS_DIR / "random_forest_fraud_v1.0.joblib")
    joblib.dump(fitted_models["XGBoost"], config.ARTIFACTS_DIR / "xgboost_fraud_v1.0.joblib")
    joblib.dump(fitted_models["Isolation Forest"], config.ARTIFACTS_DIR / "isolation_forest_fraud_v1.0.joblib")

    # 6. Select Best Performing Supervised Model based on F1-Score and PR-AUC
    # We prefer XGBoost as the production champion when metrics are competitive
    supervised_models = {k: v for k, v in metrics_results.items() if k != "Isolation Forest"}
    if "XGBoost" in supervised_models and supervised_models["XGBoost"]["f1_score"] >= 0.90:
        best_model_name = "XGBoost"
    else:
        best_model_name = max(supervised_models, key=lambda k: (supervised_models[k]["f1_score"], supervised_models[k]["pr_auc"]))

    best_model = fitted_models[best_model_name]
    best_metrics = metrics_results[best_model_name]

    print(f"\n======================================================================")
    print(f"BEST PERFORMING MODEL SELECTED: {best_model_name}")
    print(f"F1-Score: {best_metrics['f1_score']} | Recall: {best_metrics['recall']} | PR-AUC: {best_metrics['pr_auc']}")
    print(f"======================================================================")

    # Save Best Model as Active Production Model
    joblib.dump(best_model, config.ACTIVE_MODEL_PATH)
    print(f"Active model saved to {config.ACTIVE_MODEL_PATH}")

    # 7. Initialize and Persist SHAP Explainer
    print("Fitting SHAP TreeExplainer on trained model...")
    from models.explainer import FraudSHAPExplainer
    explainer = FraudSHAPExplainer(best_model, X_train_scaled)
    explainer.save(config.SHAP_EXPLAINER_PATH)

    # 8. Save Model Metadata
    metadata = {
        "version": "1.0",
        "active_model_name": best_model_name,
        "trained_timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "training_samples": len(X_train_final),
        "test_samples": len(X_test_scaled),
        "features": preprocessor.feature_names,
        "metrics": best_metrics
    }

    with open(config.METADATA_PATH, "w") as f:
        json.dump(metadata, f, indent=4)

    with open(config.ALL_METRICS_PATH, "w") as f:
        json.dump(metrics_results, f, indent=4)

    print(f"Saved evaluation metrics to {config.ALL_METRICS_PATH}")
    print(f"Saved active model metadata to {config.METADATA_PATH}")

    return best_model, preprocessor, metrics_results

if __name__ == "__main__":
    train_and_compare_all_models(apply_smote=True)

import json
import hmac
import time
import uuid
import os
import io
import psutil
from datetime import datetime
from pathlib import Path
from flask import Flask, Response, render_template, request, jsonify, send_file
import pandas as pd
import numpy as np
import joblib

import config
from database import get_db_connection
from models.preprocessor import FraudDataPreprocessor
from models.explainer import FraudSHAPExplainer
from models.adaptive_learner import AdaptiveLearningManager

app = Flask(__name__)
app.config["SECRET_KEY"] = config.SECRET_KEY
app.config["MAX_CONTENT_LENGTH"] = config.MAX_CONTENT_LENGTH
app.config["DEMO_PASSWORD"] = config.DEMO_PASSWORD

# Global in-memory cache for models and explainers
ACTIVE_MODEL = None
PREPROCESSOR = None
SHAP_EXPLAINER = None
ADAPTIVE_MANAGER = None
MODEL_METADATA = {}


@app.before_request
def require_demo_password():
    password = app.config["DEMO_PASSWORD"]
    if password is None:
        return None

    auth = request.authorization
    if auth and auth.password and hmac.compare_digest(auth.password, password):
        return None

    return Response(
        "Authentication required.",
        401,
        {"WWW-Authenticate": 'Basic realm="Fraud Detector Demo"'},
    )


def load_system_artifacts():
    global ACTIVE_MODEL, PREPROCESSOR, SHAP_EXPLAINER, ADAPTIVE_MANAGER, MODEL_METADATA

    if config.ACTIVE_MODEL_PATH.exists():
        ACTIVE_MODEL = joblib.load(config.ACTIVE_MODEL_PATH)
        print("Loaded active model successfully.")

    if config.PREPROCESSOR_PATH.exists():
        PREPROCESSOR = FraudDataPreprocessor.load(config.PREPROCESSOR_PATH)
        print("Loaded preprocessor successfully.")

    if (
        ACTIVE_MODEL is not None
        and PREPROCESSOR is not None
        and config.TRAIN_DATASET_PATH.exists()
    ):
        training_data = pd.read_csv(config.TRAIN_DATASET_PATH)
        background_data = training_data.sample(
            n=min(100, len(training_data)),
            random_state=42,
        )
        SHAP_EXPLAINER = FraudSHAPExplainer(
            ACTIVE_MODEL,
            PREPROCESSOR.transform(background_data),
        )
        print("Rebuilt SHAP explainer from the active model and training data.")

    if config.METADATA_PATH.exists():
        with open(config.METADATA_PATH, "r") as f:
            MODEL_METADATA = json.load(f)

    ADAPTIVE_MANAGER = AdaptiveLearningManager()

# Load artifacts on start
load_system_artifacts()

def get_process_memory():
    return round(psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024), 2)

# ==========================================
# WEB PAGE ROUTES
# ==========================================

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/real-time")
def real_time():
    return render_template("real_time.html")

@app.route("/explainability")
def explainability():
    return render_template("explainability.html")

@app.route("/model-comparison")
def model_comparison():
    return render_template("model_comparison.html")

@app.route("/adaptive")
def adaptive():
    return render_template("adaptive.html")

@app.route("/transactions")
def transactions():
    return render_template("transactions.html")

@app.route("/batch-upload")
def batch_upload():
    return render_template("batch_upload.html")

# ==========================================
# REST API ENDPOINTS
# ==========================================

@app.route("/api/stats", methods=["GET"])
def api_stats():
    """
    Returns high-level KPI metrics for the cybersecurity dashboard.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM transactions")
    total_tx = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM transactions WHERE prediction = 1")
    fraud_tx = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM transactions WHERE prediction = 0")
    legit_tx = cursor.fetchone()[0]

    cursor.execute("SELECT AVG(latency_ms) FROM transactions")
    avg_latency = cursor.fetchone()[0] or 0.0

    cursor.execute("""
        SELECT COUNT(*) FROM transactions 
        WHERE is_verified_fraud IS NOT NULL
    """)
    verified_count = cursor.fetchone()[0]

    # Recent risk distribution
    cursor.execute("""
        SELECT risk_tier, COUNT(*) as count 
        FROM transactions 
        GROUP BY risk_tier
    """)
    tiers = {row["risk_tier"]: row["count"] for row in cursor.fetchall()}

    # Recent alerts
    cursor.execute("""
        SELECT transaction_id, type, amount, risk_score, risk_tier, timestamp
        FROM transactions
        WHERE prediction = 1
        ORDER BY id DESC LIMIT 5
    """)
    recent_alerts = [dict(row) for row in cursor.fetchall()]

    conn.close()

    fraud_rate = round((fraud_tx / total_tx * 100), 2) if total_tx > 0 else 0.0

    return jsonify({
        "total_transactions": total_tx,
        "fraudulent_transactions": fraud_tx,
        "legitimate_transactions": legit_tx,
        "fraud_rate_pct": fraud_rate,
        "average_latency_ms": round(avg_latency, 2),
        "verified_feedback_count": verified_count,
        "risk_tiers": {
            "LOW": tiers.get("LOW", 0),
            "MEDIUM": tiers.get("MEDIUM", 0),
            "HIGH": tiers.get("HIGH", 0),
            "CRITICAL": tiers.get("CRITICAL", 0)
        },
        "recent_alerts": recent_alerts,
        "active_model": {
            "name": MODEL_METADATA.get("active_model_name", "XGBoost Classifier"),
            "version": MODEL_METADATA.get("version", "1.0"),
            "metrics": MODEL_METADATA.get("metrics", {})
        }
    })

@app.route("/api/predict", methods=["POST"])
def api_predict():
    """
    Real-Time Transaction Scoring & SHAP Explainability Engine.
    Accepts transaction payload, predicts fraud probability, measures latency/memory,
    computes SHAP attributions, stores audit log, and returns full explainable verdict.
    """
    if ACTIVE_MODEL is None or PREPROCESSOR is None:
        load_system_artifacts()

    data = request.get_json(force=True, silent=True)
    if not data:
        return jsonify({"success": False, "error": "Invalid JSON body provided."}), 400

    # Validate input
    valid, msg = PREPROCESSOR.validate_single_transaction(data)
    if not valid:
        return jsonify({"success": False, "error": msg}), 400

    # Measure inference latency and memory
    mem_before = get_process_memory()
    t_start = time.perf_counter()

    # Preprocess & Feature Engineering
    X_scaled = PREPROCESSOR.transform_single(data)

    # Model Prediction
    risk_score = float(ACTIVE_MODEL.predict_proba(X_scaled)[0, 1])
    is_fraud = int(risk_score >= 0.50)

    t_end = time.perf_counter()
    latency_ms = round((t_end - t_start) * 1000.0, 2)
    mem_after = get_process_memory()
    memory_mb = max(0.01, round(mem_after - mem_before, 2))

    # Assign Risk Tier
    if risk_score < 0.25:
        risk_tier = "LOW"
    elif risk_score < 0.60:
        risk_tier = "MEDIUM"
    elif risk_score < 0.85:
        risk_tier = "HIGH"
    else:
        risk_tier = "CRITICAL"

    tier_info = config.RISK_TIERS[risk_tier]

    # Generate SHAP Explanation
    explanation = {}
    if SHAP_EXPLAINER is not None:
        try:
            explanation = SHAP_EXPLAINER.explain_transaction(X_scaled, data)
        except Exception as e:
            print(f"SHAP explanation computation error: {e}")
            explanation = {"error": f"SHAP explanation fallback: {str(e)}"}

    tx_id = f"TXN-{uuid.uuid4().hex[:8].upper()}"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Persist Transaction in SQLite Database
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO transactions (
                transaction_id, step, type, amount, name_orig, oldbalance_orig, newbalance_orig,
                name_dest, oldbalance_dest, newbalance_dest, prediction, risk_score, risk_tier,
                latency_ms, memory_mb, model_version, explanation_json, timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            tx_id, int(data["step"]), str(data["type"]).upper(), float(data["amount"]),
            str(data.get("nameOrig", f"C{uuid.uuid4().hex[:7]}")),
            float(data["oldbalanceOrg"]), float(data["newbalanceOrig"]),
            str(data.get("nameDest", f"C{uuid.uuid4().hex[:7]}")),
            float(data["oldbalanceDest"]), float(data["newbalanceDest"]),
            is_fraud, round(risk_score, 4), risk_tier,
            latency_ms, memory_mb, MODEL_METADATA.get("version", "1.0"),
            json.dumps(explanation), timestamp
        ))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Database insertion error: {e}")

    return jsonify({
        "success": True,
        "transaction_id": tx_id,
        "timestamp": timestamp,
        "prediction": is_fraud,
        "prediction_label": "FRAUDULENT" if is_fraud else "LEGITIMATE",
        "risk_score": round(risk_score, 4),
        "risk_percentage": round(risk_score * 100, 2),
        "risk_tier": risk_tier,
        "recommended_action": tier_info["action"],
        "badge_class": tier_info["badge"],
        "performance": {
            "latency_ms": latency_ms,
            "memory_mb": memory_mb
        },
        "model_version": MODEL_METADATA.get("version", "1.0"),
        "explanation": explanation
    })

@app.route("/api/transactions", methods=["GET"])
def api_get_transactions():
    """
    Returns paginated, searchable, and filterable list of transactions.
    """
    page = int(request.args.get("page", 1))
    limit = int(request.args.get("limit", 20))
    offset = (page - 1) * limit

    tier = request.args.get("tier", "").strip().upper()
    tx_type = request.args.get("type", "").strip().upper()
    search = request.args.get("search", "").strip()

    conn = get_db_connection()
    cursor = conn.cursor()

    query = "SELECT * FROM transactions WHERE 1=1"
    params = []

    if tier in ["LOW", "MEDIUM", "HIGH", "CRITICAL"]:
        query += " AND risk_tier = ?"
        params.append(tier)

    if tx_type in config.SUPPORTED_TRANSACTION_TYPES:
        query += " AND type = ?"
        params.append(tx_type)

    if search:
        query += " AND (transaction_id LIKE ? OR name_orig LIKE ? OR name_dest LIKE ?)"
        term = f"%{search}%"
        params.extend([term, term, term])

    # Count total matching
    count_query = query.replace("SELECT *", "SELECT COUNT(*)")
    cursor.execute(count_query, params)
    total_records = cursor.fetchone()[0]

    # Fetch rows
    query += " ORDER BY id DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    cursor.execute(query, params)
    rows = [dict(row) for row in cursor.fetchall()]

    for r in rows:
        if r.get("explanation_json"):
            try:
                r["explanation"] = json.loads(r["explanation_json"])
            except Exception:
                r["explanation"] = {}
            del r["explanation_json"]

    conn.close()

    return jsonify({
        "page": page,
        "limit": limit,
        "total_records": total_records,
        "total_pages": int(np.ceil(total_records / limit)) if limit > 0 else 1,
        "transactions": rows
    })

@app.route("/api/transaction/<tx_id>", methods=["GET"])
def api_get_single_transaction(tx_id):
    """
    Returns full details, features, and XAI explanations for an individual transaction.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM transactions WHERE transaction_id = ?", (tx_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return jsonify({"success": False, "error": "Transaction not found."}), 404

    res = dict(row)
    if res.get("explanation_json"):
        try:
            res["explanation"] = json.loads(res["explanation_json"])
        except Exception:
            res["explanation"] = {}

    return jsonify({"success": True, "transaction": res})

@app.route("/api/feedback", methods=["POST"])
def api_submit_feedback():
    """
    Investigator Feedback Loop for Adaptive Machine Learning.
    Allows investigators to label or correct verified fraud cases.
    """
    data = request.get_json(force=True, silent=True)
    if not data or "transaction_id" not in data or "is_verified_fraud" not in data:
        return jsonify({"success": False, "error": "Missing required fields."}), 400

    tx_id = data["transaction_id"]
    verified = int(data["is_verified_fraud"])
    notes = str(data.get("notes", "Investigator manual audit"))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE transactions
        SET is_verified_fraud = ?, verification_notes = ?
        WHERE transaction_id = ?
    """, (verified, notes, tx_id))

    conn.commit()

    # Check how many verified transactions exist in pool
    cursor.execute("SELECT COUNT(*) FROM transactions WHERE is_verified_fraud IS NOT NULL")
    pool_size = cursor.fetchone()[0]
    conn.close()

    return jsonify({
        "success": True,
        "transaction_id": tx_id,
        "is_verified_fraud": verified,
        "verified_pool_size": pool_size,
        "ready_for_retraining": pool_size >= config.DRIFT_CONFIG["min_retrain_samples"]
    })

@app.route("/api/model-comparison", methods=["GET"])
def api_model_comparison():
    """
    Returns comparative evaluation metrics across Logistic Regression,
    Random Forest, XGBoost, and Isolation Forest.
    """
    if config.ALL_METRICS_PATH.exists():
        with open(config.ALL_METRICS_PATH, "r") as f:
            metrics = json.load(f)
        return jsonify({
            "success": True,
            "models": metrics,
            "active_model_name": MODEL_METADATA.get("active_model_name", "XGBoost")
        })

    return jsonify({"success": False, "error": "Evaluation metrics not available."}), 404

@app.route("/api/drift-status", methods=["GET"])
def api_drift_status():
    """
    Concept Drift & Distribution Monitoring endpoint.
    Computes Kolmogorov-Smirnov test and Population Stability Index (PSI)
    between baseline training transactions and recent live stream.
    """
    global ADAPTIVE_MANAGER
    if ADAPTIVE_MANAGER is None:
        ADAPTIVE_MANAGER = AdaptiveLearningManager()

    conn = get_db_connection()
    # Read last 200 transactions
    recent_df = pd.read_sql_query("""
        SELECT step, type, amount, oldbalance_orig as oldbalanceOrg,
               newbalance_orig as newbalanceOrig, oldbalance_dest as oldbalanceDest,
               newbalance_dest as newbalanceDest
        FROM transactions
        ORDER BY id DESC LIMIT 200
    """, conn)
    conn.close()

    drift_report = ADAPTIVE_MANAGER.monitor_drift(recent_df)
    return jsonify({"success": True, "report": drift_report})

@app.route("/api/adaptive-retrain", methods=["POST"])
def api_adaptive_retrain():
    """
    Triggers periodic adaptive model retraining using verified feedback pool.
    Increments model version, validates against test benchmark, and promotes if safe.
    """
    global ADAPTIVE_MANAGER
    if ADAPTIVE_MANAGER is None:
        ADAPTIVE_MANAGER = AdaptiveLearningManager()

    conn = get_db_connection()
    feedback_df = pd.read_sql_query("""
        SELECT step, type, amount, name_orig as nameOrig,
               oldbalance_orig as oldbalanceOrg, newbalance_orig as newbalanceOrig,
               name_dest as nameDest, oldbalance_dest as oldbalanceDest,
               newbalance_dest as newbalanceDest, is_verified_fraud as isFraud,
               0 as isFlaggedFraud
        FROM transactions
        WHERE is_verified_fraud IS NOT NULL
    """, conn)
    conn.close()

    if len(feedback_df) < config.DRIFT_CONFIG["min_retrain_samples"]:
        return jsonify({
            "success": False,
            "error": f"Need at least {config.DRIFT_CONFIG['min_retrain_samples']} verified records. Current: {len(feedback_df)}."
        }), 400

    retrain_res = ADAPTIVE_MANAGER.trigger_adaptive_retraining(feedback_df)

    if retrain_res.get("success"):
        # Reload artifacts in memory
        load_system_artifacts()

        # Log into SQLite retraining history
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO retraining_history (
                version_from, version_to, num_new_samples, f1_before, f1_after, status, timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            retrain_res["version_from"], retrain_res["version_to"], retrain_res["new_samples_added"],
            retrain_res["f1_before"], retrain_res["f1_after"], "PROMOTED",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        conn.commit()
        conn.close()

    return jsonify(retrain_res)

@app.route("/api/sample-inputs", methods=["GET"])
def api_sample_inputs():
    """
    Returns pre-configured sample transactions for 1-click live testing.
    """
    if config.SAMPLE_INPUTS_PATH.exists():
        with open(config.SAMPLE_INPUTS_PATH, "r") as f:
            samples = json.load(f)
        return jsonify({"success": True, "samples": samples})
    return jsonify({"success": False, "samples": []})

@app.route("/api/batch-upload", methods=["POST"])
def api_batch_upload():
    """
    Uploads a CSV dataset, validates schema, scores transactions in batch,
    computes summary statistics, and returns scored preview.
    """
    if "file" not in request.files:
        return jsonify({"success": False, "error": "No file uploaded."}), 400

    file = request.files["file"]
    if not file.filename.endswith(".csv"):
        return jsonify({"success": False, "error": "Only CSV files are accepted."}), 400

    try:
        df = pd.read_csv(file)
        valid, msg = PREPROCESSOR.validate_dataframe(df)
        if not valid:
            return jsonify({"success": False, "error": f"Dataset validation failed: {msg}"}), 400

        # Feature engineering and batch transformation
        X_scaled = PREPROCESSOR.transform(df)

        t0 = time.perf_counter()
        probabilities = ACTIVE_MODEL.predict_proba(X_scaled)[:, 1]
        t1 = time.perf_counter()
        total_latency_ms = round((t1 - t0) * 1000.0, 2)
        avg_latency_ms = round(total_latency_ms / len(df), 3)

        df["fraud_risk_score"] = np.round(probabilities, 4)
        df["prediction"] = np.where(df["fraud_risk_score"] >= 0.50, 1, 0)
        df["risk_tier"] = np.where(
            df["fraud_risk_score"] >= 0.85, "CRITICAL",
            np.where(df["fraud_risk_score"] >= 0.60, "HIGH",
                     np.where(df["fraud_risk_score"] >= 0.25, "MEDIUM", "LOW"))
        )

        n_fraud = int(df["prediction"].sum())
        n_legit = len(df) - n_fraud
        fraud_pct = round(float(n_fraud / len(df) * 100), 2)

        # Save processed file to uploads directory
        save_filename = f"scored_{int(time.time())}_{file.filename}"
        save_path = config.UPLOAD_DIR / save_filename
        df.to_csv(save_path, index=False)

        # Preview first 50 rows
        preview_rows = df.head(50).to_dict(orient="records")

        return jsonify({
            "success": True,
            "filename": file.filename,
            "saved_file": save_filename,
            "total_rows": len(df),
            "fraud_detected": n_fraud,
            "legitimate_rows": n_legit,
            "fraud_rate_pct": fraud_pct,
            "total_latency_ms": total_latency_ms,
            "avg_latency_per_row_ms": avg_latency_ms,
            "preview": preview_rows
        })

    except Exception as e:
        return jsonify({"success": False, "error": f"Error processing file: {str(e)}"}), 500

@app.route("/api/download-scored/<filename>", methods=["GET"])
def api_download_scored(filename):
    file_path = config.UPLOAD_DIR / filename
    if file_path.exists():
        return send_file(file_path, as_attachment=True)
    return jsonify({"error": "File not found."}), 404

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=config.PORT, debug=False)

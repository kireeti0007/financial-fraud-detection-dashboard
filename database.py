import sqlite3
import json
import time
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent
sys.path.append(str(BASE_DIR))
import config

def get_db_connection():
    conn = sqlite3.connect(str(config.DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_database():
    """
    Initializes SQLite tables for transactions, model metrics, drift logs, and retraining history.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Transactions Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        transaction_id TEXT UNIQUE NOT NULL,
        step INTEGER NOT NULL,
        type TEXT NOT NULL,
        amount REAL NOT NULL,
        name_orig TEXT NOT NULL,
        oldbalance_orig REAL NOT NULL,
        newbalance_orig REAL NOT NULL,
        name_dest TEXT NOT NULL,
        oldbalance_dest REAL NOT NULL,
        newbalance_dest REAL NOT NULL,
        prediction INTEGER NOT NULL,
        risk_score REAL NOT NULL,
        risk_tier TEXT NOT NULL,
        latency_ms REAL NOT NULL,
        memory_mb REAL NOT NULL,
        model_version TEXT NOT NULL,
        explanation_json TEXT,
        is_verified_fraud INTEGER DEFAULT NULL,
        verification_notes TEXT DEFAULT NULL,
        timestamp TEXT NOT NULL
    );
    """)

    # 2. Model Metrics Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS model_metrics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        model_name TEXT NOT NULL,
        version TEXT NOT NULL,
        accuracy REAL NOT NULL,
        precision REAL NOT NULL,
        recall REAL NOT NULL,
        f1_score REAL NOT NULL,
        roc_auc REAL NOT NULL,
        pr_auc REAL NOT NULL,
        fpr REAL NOT NULL,
        latency_ms REAL NOT NULL,
        memory_mb REAL NOT NULL,
        is_active INTEGER DEFAULT 0,
        created_at TEXT NOT NULL
    );
    """)

    # 3. Drift Logs Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS drift_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        feature_name TEXT NOT NULL,
        psi_score REAL NOT NULL,
        ks_statistic REAL NOT NULL,
        ks_pvalue REAL NOT NULL,
        drift_level TEXT NOT NULL,
        drift_detected INTEGER NOT NULL,
        timestamp TEXT NOT NULL
    );
    """)

    # 4. Retraining History Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS retraining_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        version_from TEXT NOT NULL,
        version_to TEXT NOT NULL,
        num_new_samples INTEGER NOT NULL,
        f1_before REAL NOT NULL,
        f1_after REAL NOT NULL,
        status TEXT NOT NULL,
        timestamp TEXT NOT NULL
    );
    """)

    conn.commit()
    conn.close()
    print("Database tables initialized successfully.")

def seed_initial_transactions():
    """
    Seeds initial transactions into SQLite if table is empty.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM transactions")
    count = cursor.fetchone()[0]

    if count == 0:
        print("Seeding initial transactions for demonstration...")
        # Load sample inputs and a few test transactions
        import pandas as pd
        if config.TEST_DATASET_PATH.exists():
            df_test = pd.read_csv(config.TEST_DATASET_PATH).head(30)
            from models.preprocessor import FraudDataPreprocessor
            from models.explainer import FraudSHAPExplainer

            try:
                import joblib
                model = joblib.load(config.ACTIVE_MODEL_PATH)
                preprocessor = FraudDataPreprocessor.load(config.PREPROCESSOR_PATH)
                explainer = FraudSHAPExplainer.load(config.SHAP_EXPLAINER_PATH)

                with open(config.METADATA_PATH, "r") as f:
                    meta = json.load(f)
                version = meta.get("version", "1.0")

                for i, row in df_test.iterrows():
                    tx_dict = {
                        "step": int(row["step"]),
                        "type": str(row["type"]),
                        "amount": float(row["amount"]),
                        "nameOrig": str(row["nameOrig"]),
                        "oldbalanceOrg": float(row["oldbalanceOrg"]),
                        "newbalanceOrig": float(row["newbalanceOrig"]),
                        "nameDest": str(row["nameDest"]),
                        "oldbalanceDest": float(row["oldbalanceDest"]),
                        "newbalanceDest": float(row["newbalanceDest"])
                    }

                    tx_id = f"TXN-{100000 + i}"
                    t0 = time.perf_counter()
                    X_scaled = preprocessor.transform_single(tx_dict)
                    prob = float(model.predict_proba(X_scaled)[0, 1])
                    t1 = time.perf_counter()
                    latency = round((t1 - t0) * 1000.0, 2)

                    pred = 1 if prob >= 0.50 else 0
                    if prob < 0.25:
                        tier = "LOW"
                    elif prob < 0.60:
                        tier = "MEDIUM"
                    elif prob < 0.85:
                        tier = "HIGH"
                    else:
                        tier = "CRITICAL"

                    # Explain
                    exp = explainer.explain_transaction(X_scaled, tx_dict)

                    cursor.execute("""
                        INSERT INTO transactions (
                            transaction_id, step, type, amount, name_orig, oldbalance_orig, newbalance_orig,
                            name_dest, oldbalance_dest, newbalance_dest, prediction, risk_score, risk_tier,
                            latency_ms, memory_mb, model_version, explanation_json, is_verified_fraud, timestamp
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        tx_id, tx_dict["step"], tx_dict["type"], tx_dict["amount"],
                        tx_dict["nameOrig"], tx_dict["oldbalanceOrg"], tx_dict["newbalanceOrig"],
                        tx_dict["nameDest"], tx_dict["oldbalanceDest"], tx_dict["newbalanceDest"],
                        pred, round(prob, 4), tier, latency, 0.05, version,
                        json.dumps(exp), int(row["isFraud"]), time.strftime("%Y-%m-%d %H:%M:%S")
                    ))
                conn.commit()
                print("Seeded 30 initial transactions into database.")
            except Exception as e:
                print(f"Initial transaction seeding skipped: {e}")

    conn.close()

if __name__ == "__main__":
    init_database()
    seed_initial_transactions()

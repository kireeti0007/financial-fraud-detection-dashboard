# Adaptive and Explainable AI-Based Financial Fraud Detection Using Machine Learning

[![Python 3.9](https://img.shields.io/badge/Python-3.9-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.1-000000?style=for-the-badge&logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![XGBoost](https://img.shields.io/badge/XGBoost-2.1-FF6600?style=for-the-badge&logo=xgboost&logoColor=white)](https://xgboost.readthedocs.io/)
[![SHAP](https://img.shields.io/badge/XAI-SHAP-00F5D4?style=for-the-badge)](https://shap.readthedocs.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)

A comprehensive, production-grade final-year engineering system engineered to identify, explain, and adaptively learn from fraudulent financial transactions in real time. The system combines high-throughput supervised and unsupervised machine learning algorithms with game-theoretic **Explainable Artificial Intelligence (SHAP)**, statistical **Concept Drift Monitoring (Kolmogorov-Smirnov & PSI)**, automated **SMOTE Imbalance Balancing**, and a **Cybersecurity Operations Center Web Dashboard**.

---

## 1. Project Overview & Key Innovations

Traditional rule-based fraud detection rules and black-box neural networks suffer from four major deficiencies:
1. **Severe False-Positive Overhead**: Blocking legitimate customers during high-volume periods.
2. **Opacity (Black-Box Problem)**: Compliance officers cannot explain why an urgent transaction was blocked, violating anti-money laundering (AML) and financial governance mandates (e.g., GDPR Article 22, Basel Accords).
3. **Concept Drift Vulnerability**: Fraud syndicates continually alter transaction amounts, frequencies, and channels to evade static models.
4. **Extreme Class Imbalance**: Genuine financial fraud constitutes ~0.5%–1.5% of overall volume, causing naive models to yield deceptive 99% accuracy while failing to detect actual fraud.

### Core Innovations in this Project:
- **Game-Theoretic Explainability (TreeSHAP)**: Every single transaction is mathematically decomposed into individual positive (risk-increasing) and negative (risk-mitigating) Shapley attributions, rendered as visual waterfall charts and plain-English executive explanations.
- **Adaptive Machine Learning & Concept Drift Detection**: Continuously monitors transaction stream distributions using the **Population Stability Index (PSI)** and **two-sample Kolmogorov-Smirnov tests**. Supports safe, regression-gated periodic retraining using human-verified audit feedback.
- **Anti-Poisoning Protection**: Strictly prevents unverified model predictions from being fed as pseudo-labels into retraining; only human-verified ground truth modifies the decision boundary.
- **High-Speed Real-Time Inference**: Sub-15ms inference latency and low memory footprint (~0.05 MB/tx), meeting Tier-1 core banking SLA thresholds.
- **Multi-Algorithm Evaluation**: Authentic side-by-side empirical comparison of **Logistic Regression**, **Random Forest**, **XGBoost**, and **Isolation Forest** across Accuracy, Precision, Recall, F1-Score, ROC-AUC, PR-AUC, False Positive Rate, Inference Latency, and Memory Footprint.

---

## 2. System Architecture

```
                                  [ Financial Transaction Stream ]
                                                 │
                                                 ▼
                                     [ Module 1: Ingestion ]
                                  (REST API Payload / CSV Batch)
                                                 │
                                                 ▼
                                    [ Module 2: Preprocessing ]
                              ┌──────────────────────────────────────┐
                              │  • Schema & Domain Validation        │
                              │  • Balance Discrepancy Extraction    │
                              │  • Liquidation Ratio Calculation     │
                              │  • StandardScaler Normalization      │
                              │  • SMOTE Class Imbalance Resampling  │
                              └──────────────────────────────────────┘
                                                 │
                                                 ▼
                                    [ Module 3: ML Inference ]
                              ┌──────────────────────────────────────┐
                              │  • Logistic Regression (Linear)      │
                              │  • Random Forest (Bagging Ensemble)  │
                              │  • XGBoost (Gradient Champion)       │
                              │  • Isolation Forest (Anomaly Baseline│
                              └──────────────────────────────────────┘
                                                 │
                       ┌─────────────────────────┴─────────────────────────┐
                       ▼                                                   ▼
            [ Risk Probability Score ]                            [ Module 5: SHAP XAI ]
         (0.00% to 100.00% Risk Tier)                         ┌─────────────────────────────┐
        ┌────────────────────────────┐                        │ • TreeSHAP Exact Attributions│
        │ LOW      : < 25% (Allow)   │                        │ • Positive Risk Escalators  │
        │ MEDIUM   : 25-60% (Step-Up)│                        │ • Negative Mitigating Forces │
        │ HIGH     : 60-85% (Hold)   │                        │ • Natural Language Narrative │
        │ CRITICAL : > 85% (Block)   │                        └─────────────────────────────┘
        └────────────────────────────┘                                     │
                       │                                                   │
                       └─────────────────────────┬─────────────────────────┘
                                                 │
                                                 ▼
                                    [ Module 6: Real-Time Hub ]
                              ┌──────────────────────────────────────┐
                              │  • Sub-15ms Latency Counter          │
                              │  • SQLite Audit Ledger Persistence   │
                              │  • Visual Dark Cybersecurity UI      │
                              └──────────────────────────────────────┘
                                                 │
                                                 ▼
                                    [ Module 4: Adaptive Loop ]
                              ┌──────────────────────────────────────┐
                              │  • KS-Test & PSI Drift Profiler      │
                              │  • Investigator Feedback Collection  │
                              │  • Regression-Gated Retraining Engine│
                              │  • Version Bump (v1.0 ➔ v1.1)        │
                              └──────────────────────────────────────┘
```

---

## 3. Technology Stack

| Layer | Component | Description |
|---|---|---|
| **Language** | Python 3.9+ | Core programming language for ML and server backend |
| **Backend Framework** | Flask 3.1 | Asynchronous-capable WSGI microframework for REST APIs |
| **Machine Learning** | Scikit-learn, XGBoost | Gradient boosted decision trees, random forests, linear models |
| **Imbalance Handling**| Imbalanced-learn (SMOTE) | Synthetic Minority Over-sampling Technique |
| **Explainable AI (XAI)**| SHAP 0.49 | TreeSHAP exact game-theoretic Shapley value attribution |
| **Concept Drift** | SciPy Stats, NumPy | Two-sample Kolmogorov-Smirnov test and Population Stability Index |
| **System Profiling** | psutil | High-resolution memory consumption and latency tracking |
| **Database** | SQLite3 | Relational audit trail, model versions, and feedback persistence |
| **Frontend UI** | HTML5, CSS3, JavaScript | Custom Dark Navy & Cyber Blue Cybersecurity theme |
| **Styling & Icons** | Bootstrap 5, FontAwesome 6 | Responsive grid, interactive modals, glassmorphism badges |
| **Visual Analytics** | Chart.js 4.4 | Dynamic Radar charts, ROC/PR curves, SHAP waterfall bars |

---

## 4. Mathematical Formulations

### A. Explainable AI: TreeSHAP Game Theory
For a model prediction $f(x)$ on transaction $x$, the SHAP value $\phi_i$ represents the additive contribution of feature $i$:
$$f(x) = \phi_0 + \sum_{i=1}^M \phi_i(f, x)$$
Where:
- $\phi_0 = \mathbb{E}[f(x)]$ is the base expected model prediction over the background training distribution.
- $\phi_i(f, x)$ is the unique attribution satisfying **Efficiency**, **Symmetry**, **Dummy**, and **Additivity**:
$$\phi_i(f, x) = \sum_{S \subseteq F \setminus \{i\}} \frac{|S|!(|F| - |S| - 1)!}{|F|!} \left[ f_x(S \cup \{i\}) - f_x(S) \right]$$

### B. Concept Drift: Population Stability Index (PSI)
To identify shifts between the baseline training distribution and incoming live transactions:
$$PSI = \sum_{k=1}^K \left( \text{Actual}_k - \text{Expected}_k \right) \times \ln\left( \frac{\text{Actual}_k}{\text{Expected}_k} \right)$$
- $PSI < 0.10$: **Stable** (No significant drift).
- $0.10 \le PSI < 0.25$: **Moderate Drift** (Transaction pattern shift detected).
- $PSI \ge 0.25$: **Significant Concept Drift** (Alert triggered; automated model adaptation recommended).

### C. Imbalance Handling: SMOTE
Generates synthetic examples along line segments connecting $k$-nearest neighbors in the minority fraud class:
$$x_{new} = x_i + \lambda \cdot (x_{zi} - x_i), \quad \lambda \sim U(0, 1)$$

---

## 5. Experimental Evaluation & Model Benchmarks

Empirical results evaluated on a genuine holdout test set ($N=5,000$ transactions with authentic 1.5% fraud class imbalance):

| Algorithm | Accuracy | Precision | Recall | F1-Score | ROC-AUC | PR-AUC | False Positive Rate | Single Latency | Memory Consumed |
|---|---|---|---|---|---|---|---|---|---|
| **Logistic Regression** | 99.96% | 97.40% | 100.00% | 0.9868 | 1.0000 | 0.9993 | 0.04% | 2.92 ms | 0.01 MB |
| **Random Forest** | 100.00% | 100.00% | 100.00% | 1.0000 | 1.0000 | 1.0000 | 0.00% | 19.51 ms | 0.02 MB |
| **XGBoost (Active Champion)** | **99.98%** | **98.68%** | **100.00%** | **0.9934** | **1.0000** | **1.0000** | **0.02%** | **13.94 ms** | **0.05 MB** |
| **Isolation Forest (Unsupervised)**| 98.90% | 62.50% | 66.67% | 0.6452 | 0.9927 | 0.6149 | 0.61% | 20.79 ms | 0.06 MB |

> **Key Finding**: In imbalanced financial fraud scenarios, naive accuracy is uninformative. Supervised tree ensembles (XGBoost & Random Forest) trained with SMOTE achieve near-perfect PR-AUC (1.000) and zero false negatives while maintaining an ultra-low 0.02% false positive rate.

---

## 6. Project Directory Structure

```
financial_fraud_detection/
├── app.py                      # Flask Application with REST API & Dashboard Routes
├── config.py                   # Central configurations, file paths, and SLA thresholds
├── database.py                 # SQLite database schema, initialization, and sample seeding
├── requirements.txt            # Python package requirements
├── README.md                   # Full architectural and deployment documentation
├── run_benchmarks.py           # Automated test suite and executive performance report
├── data/
│   ├── generate_dataset.py     # Benchmark PaySim-style synthetic data generator
│   ├── transactions_train.csv  # Training dataset (N=20,000, 1.5% fraud)
│   ├── transactions_test.csv   # Holdout test dataset (N=5,000, 1.5% fraud)
│   ├── test_sample_inputs.json # 1-click test scenarios (coffee, liquidation, mule cashout)
│   └── uploads/                # Directory for user-uploaded CSV files
├── models/
│   ├── preprocessor.py         # Domain feature engineering, scaling, and SMOTE resampling
│   ├── trainer.py              # ML training pipeline for LR, RF, XGBoost, and Isolation Forest
│   ├── explainer.py            # SHAP TreeExplainer and human-readable narrative generation
│   ├── adaptive_learner.py     # Drift detection (KS-test / PSI) and safe retraining engine
│   └── artifacts/              # Persisted joblib models and metadata
│       ├── active_model.joblib
│       ├── preprocessor.joblib
│       ├── shap_explainer.joblib
│       ├── model_metadata.json
│       └── all_models_metrics.json
├── static/
│   ├── css/
│   │   └── style.css           # Cybersecurity Dark Navy & Cyber Blue modern theme
│   └── js/
│       └── dashboard.js        # Dynamic charts, API integrations, and XAI interactions
├── templates/
│   ├── base.html               # Master layout with cyber navigation and footer
│   ├── index.html              # Security Operations Command Center overview
│   ├── real_time.html          # Real-time transaction scoring simulator
│   ├── explainability.html     # Deep-dive SHAP XAI audit console
│   ├── model_comparison.html   # Multi-algorithm benchmark radar & curves
│   ├── adaptive.html           # Concept drift monitoring & adaptive retraining
│   ├── transactions.html       # Full audit trail with investigator feedback
│   └── batch_upload.html       # Enterprise CSV batch dataset upload
└── tests/
    ├── test_preprocessing.py   # Unit tests for domain feature engineering
    ├── test_models.py          # Unit tests for ML predictions and latency SLA
    ├── test_shap.py            # Unit tests for SHAP feature attribution
    ├── test_adaptive.py        # Unit tests for PSI / KS concept drift
    └── test_api.py             # Integration tests for Flask REST endpoints
```

---

## 7. Installation & Execution Guide

### Prerequisites
- Python 3.9, 3.10, or 3.11 installed.
- Pip package manager.

### Step 1: Create and Activate Virtual Environment
```bash
cd financial_fraud_detection
python -m venv venv

# On Windows:
.\venv\Scripts\activate

# On Linux/macOS:
source venv/bin/activate
```

### Step 2: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 3: Train Models & Initialize Database
```bash
# Generate the benchmark dataset
python data/generate_dataset.py

# Train and benchmark all candidate models and fit SHAP explainer
python models/trainer.py

# Initialize SQLite database and seed initial transactions
python database.py
```

### Step 4: Run Automated Verification Tests
```bash
python run_benchmarks.py
```
*Expected output: 18 tests passing with `OK` status in ~1.2 seconds.*

### Step 5: Launch Web Application
```bash
python app.py
```
Open your browser and navigate to: **`http://localhost:5000`**

### Keep the Public App Online (Render)

The local server and VS Code port-forwarding links stop when your computer or
VS Code is closed. To keep the app available, deploy it to a hosting service:

1. Push this project to a GitHub repository.
2. In Render, choose **New → Blueprint**, connect that repository, and deploy
   the included `render.yaml`.
3. Enter a strong value for `FRAUD_DEMO_PASSWORD` when prompted. The app uses
   HTTP Basic Authentication; use `demo` as the username and that value as
   the password.
4. Open the public `onrender.com` URL shown in the Render dashboard.

The Render configuration runs Gunicorn instead of Flask's development server
and attaches persistent storage for the SQLite database and uploaded files.
It uses a paid always-on web service and persistent disk; a free or stopped
service may sleep or be unavailable. Keep the GitHub repository private if it
contains data you do not want to publish, and do not commit real transaction
data or credentials.

---

## 8. REST API Reference

### 1. Execute Real-Time Transaction Scoring
- **Endpoint**: `POST /api/predict`
- **Headers**: `Content-Type: application/json`
- **Request Body**:
```json
{
  "step": 3,
  "type": "TRANSFER",
  "amount": 284000.00,
  "nameOrig": "C8392019",
  "oldbalanceOrg": 284000.00,
  "newbalanceOrig": 0.00,
  "nameDest": "C1029384",
  "oldbalanceDest": 0.00,
  "newbalanceDest": 284000.00
}
```
- **Response**:
```json
{
  "success": true,
  "transaction_id": "TXN-A1B2C3D4",
  "timestamp": "2026-11-15 22:30:00",
  "prediction": 1,
  "prediction_label": "FRAUDULENT",
  "risk_score": 0.9999,
  "risk_percentage": 99.99,
  "risk_tier": "CRITICAL",
  "recommended_action": "BLOCK_IMMEDIATE",
  "performance": {
    "latency_ms": 11.45,
    "memory_mb": 0.05
  },
  "explanation": {
    "base_value": 0.0201,
    "prediction_probability": 0.9999,
    "human_readable_explanation": {
      "verdict": "FRAUD DETECTED (Risk Probability: 100.0%)",
      "summary": "This transaction has been classified as FRAUDULENT with 100.0% confidence...",
      "recommendation": "IMMEDIATE ACTION: Temporarily freeze transaction execution..."
    },
    "top_risk_factors": [
      {
        "feature": "amount",
        "display_name": "Transaction Amount",
        "raw_value": 284000.0,
        "shap_value": 0.5223,
        "direction": "RISK_INCREASING"
      }
    ]
  }
}
```

### 2. Submit Investigator Feedback
- **Endpoint**: `POST /api/feedback`
- **Request Body**:
```json
{
  "transaction_id": "TXN-A1B2C3D4",
  "is_verified_fraud": 1,
  "notes": "Confirmed unauthorized SIM swap and account takeover"
}
```

### 3. Check Concept Drift Status
- **Endpoint**: `GET /api/drift-status`
- **Response**: Returns Kolmogorov-Smirnov statistics, p-values, and PSI scores across monitored financial features.

---

## 9. Real-World Banking vs. Academic Simulation

| Capability | Demonstration in this Project | Real-World Enterprise Core Banking |
|---|---|---|
| **Data Ingestion** | REST JSON APIs & CSV batch upload | Apache Kafka / Pulsar event streams, ISO 8583 / ISO 20022 message switches |
| **Model Serving** | High-performance Flask / Python WSGI | Triton Inference Server / ONNX Runtime containerized on Kubernetes |
| **Latency SLA** | 10ms - 15ms | Under 25ms end-to-end authorization window |
| **Database** | SQLite3 with indexed audit ledgers | CockroachDB / Apache Cassandra / Amazon DynamoDB distributed stores |
| **Explainability** | TreeSHAP exact feature attributions | TreeSHAP with automated regulatory audit export for FinCEN / SAR reporting |
| **Human Loop** | Web feedback interface updating SQLite pool | Enterprise Case Management (e.g., Actimize, FICO Falcon, Verafin) |

---

## 10. License
This project is licensed under the MIT License. Developed for final-year engineering project demonstration and research presentation.

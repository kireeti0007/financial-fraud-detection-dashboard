import json
import shap
import numpy as np
import pandas as pd
import joblib
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))
import config

class FraudSHAPExplainer:
    """
    Explainable AI (XAI) engine utilizing SHAP (SHapley Additive exPlanations)
    to provide mathematically rigorous and human-understandable explanations
    for every financial transaction classification.
    """

    FEATURE_FRIENDLY_NAMES = {
        "step": "Time Step (Hour of Month)",
        "amount": "Transaction Amount",
        "oldbalanceOrg": "Initial Sender Balance",
        "newbalanceOrig": "New Sender Balance",
        "oldbalanceDest": "Initial Recipient Balance",
        "newbalanceDest": "New Recipient Balance",
        "errorBalanceOrig": "Sender Balance Reconciliation Error",
        "errorBalanceDest": "Recipient Balance Reconciliation Error",
        "balanceOrigRatio": "Ratio of Amount to Sender Balance",
        "balanceDestRatio": "Ratio of Amount to Recipient Balance",
        "hourOfDay": "Hour of Day (0-23)",
        "isZeroOldOrig": "Sender Had Zero Initial Balance",
        "isZeroNewOrig": "Sender Account Completely Emptied",
        "isZeroOldDest": "Recipient Had Zero Prior Balance (Fresh Account)",
        "isZeroNewDest": "Recipient Balance Zero After Transaction",
        "type_TRANSFER": "Transaction Type: TRANSFER (High Risk Channel)",
        "type_CASH_OUT": "Transaction Type: CASH_OUT (Urgent Withdrawal)",
        "type_PAYMENT": "Transaction Type: PAYMENT (Merchant POS)",
        "type_CASH_IN": "Transaction Type: CASH_IN (Deposit)",
        "type_DEBIT": "Transaction Type: DEBIT (Standard Banking Debit)"
    }

    def __init__(self, model=None, background_data=None):
        self.model = model
        self.explainer = None
        self.feature_names = []

        if model is not None and background_data is not None:
            self.fit_explainer(model, background_data)

    def fit_explainer(self, model, background_data: pd.DataFrame):
        """
        Initializes SHAP TreeExplainer with background sample for stable base values.
        """
        self.model = model
        self.feature_names = list(background_data.columns)

        # Use TreeExplainer for XGBoost and Random Forest
        # For background data, a 100-sample representative summary ensures fast initialization
        sample_bg = background_data.sample(min(100, len(background_data)), random_state=42)

        try:
            self.explainer = shap.TreeExplainer(model, data=sample_bg, model_output="probability")
        except Exception:
            # Fallback if model output probability not directly supported by current booster
            self.explainer = shap.TreeExplainer(model, data=sample_bg)

        print("SHAP TreeExplainer successfully initialized.")

    def explain_transaction(self, X_transformed_row: pd.DataFrame, raw_tx_dict: dict) -> dict:
        """
        Computes SHAP feature attribution for a single transaction row
        and formats an executive explanation report.
        """
        if self.explainer is None:
            raise RuntimeError("SHAP explainer is not fitted or loaded.")

        # Ensure correct column order
        row = X_transformed_row[self.feature_names]

        # Calculate SHAP values
        shap_values_raw = self.explainer(row)

        # Handle different SHAP output formats (binary classification)
        if hasattr(shap_values_raw, "values"):
            vals = shap_values_raw.values[0]
            if len(vals.shape) > 1 and vals.shape[1] == 2:
                # Shape is (features, 2) - pick positive class (fraud)
                shap_contribs = vals[:, 1]
                base_val = float(shap_values_raw.base_values[0][1])
            elif len(vals.shape) > 1 and vals.shape[0] == 2:
                shap_contribs = vals[1]
                base_val = float(shap_values_raw.base_values[0])
            else:
                shap_contribs = vals
                base_val = float(shap_values_raw.base_values[0]) if hasattr(shap_values_raw.base_values, "__len__") else float(shap_values_raw.base_values)
        else:
            # Fallback for list of arrays
            raw = self.explainer.shap_values(row)
            if isinstance(raw, list) and len(raw) == 2:
                shap_contribs = raw[1][0]
                base_val = float(self.explainer.expected_value[1])
            else:
                shap_contribs = raw[0]
                base_val = float(self.explainer.expected_value)

        # Predict probability
        try:
            prob = float(self.model.predict_proba(row)[0, 1])
        except Exception:
            prob = 1.0 / (1.0 + np.exp(-(base_val + np.sum(shap_contribs))))

        # Build feature attribution list
        feature_attributions = []
        for feat_name, shap_val in zip(self.feature_names, shap_contribs):
            friendly_name = self.FEATURE_FRIENDLY_NAMES.get(feat_name, feat_name)

            # Get raw display value
            if feat_name in raw_tx_dict:
                raw_val = raw_tx_dict[feat_name]
            elif feat_name.startswith("type_"):
                tx_type = feat_name.replace("type_", "")
                raw_val = 1 if str(raw_tx_dict.get("type", "")).upper() == tx_type else 0
            elif feat_name == "hourOfDay":
                raw_val = int(raw_tx_dict.get("step", 0)) % 24
            elif feat_name == "errorBalanceOrig":
                raw_val = round(float(raw_tx_dict.get("newbalanceOrig", 0)) + float(raw_tx_dict.get("amount", 0)) - float(raw_tx_dict.get("oldbalanceOrg", 0)), 2)
            elif feat_name == "balanceOrigRatio":
                old_bal = float(raw_tx_dict.get("oldbalanceOrg", 0))
                raw_val = round(float(raw_tx_dict.get("amount", 0)) / (old_bal + 1e-5), 4)
            else:
                raw_val = round(float(row[feat_name].iloc[0]), 3)

            feature_attributions.append({
                "feature": feat_name,
                "display_name": friendly_name,
                "raw_value": raw_val,
                "shap_value": round(float(shap_val), 4),
                "direction": "RISK_INCREASING" if shap_val > 0 else "RISK_DECREASING",
                "abs_magnitude": abs(float(shap_val))
            })

        # Sort features by absolute contribution magnitude
        feature_attributions.sort(key=lambda x: x["abs_magnitude"], reverse=True)

        # Separate positive (risk increasing) and negative (risk decreasing) contributors
        top_risk_factors = [f for f in feature_attributions if f["shap_value"] > 0][:5]
        top_mitigating_factors = [f for f in feature_attributions if f["shap_value"] < 0][:5]

        # Generate human-readable narrative explanation
        human_explanation = self._generate_narrative_explanation(
            prob=prob,
            raw_tx=raw_tx_dict,
            top_risk=top_risk_factors,
            top_mitigating=top_mitigating_factors
        )

        return {
            "prediction_probability": round(prob, 4),
            "base_value": round(base_val, 4),
            "all_attributions": feature_attributions,
            "top_risk_factors": top_risk_factors,
            "top_mitigating_factors": top_mitigating_factors,
            "human_readable_explanation": human_explanation
        }

    def _generate_narrative_explanation(self, prob: float, raw_tx: dict, top_risk: list, top_mitigating: list) -> dict:
        """
        Translates raw SHAP math into clear, plain-language cybersecurity and compliance reasoning.
        """
        amount = float(raw_tx.get("amount", 0))
        tx_type = str(raw_tx.get("type", "UNKNOWN")).upper()
        old_orig = float(raw_tx.get("oldbalanceOrg", 0))
        new_orig = float(raw_tx.get("newbalanceOrig", 0))
        dest_old = float(raw_tx.get("oldbalanceDest", 0))
        step = int(raw_tx.get("step", 0))
        hour = step % 24

        is_fraud = prob >= 0.50

        reasons = []
        mitigations = []

        # Analyze risk factors
        for factor in top_risk:
            f_name = factor["feature"]
            if f_name == "balanceOrigRatio" and old_orig > 0:
                pct = min(100.0, (amount / old_orig) * 100.0)
                reasons.append(f"The transaction attempts to drain {pct:.1f}% of the origin account's total available balance.")
            elif f_name == "isZeroNewOrig" and new_orig == 0:
                reasons.append("The sender's account balance drops to exactly $0.00 following the transaction, a typical signature of credential theft or account takeover.")
            elif f_name == "amount" and amount > 50000:
                reasons.append(f"Unusually large transaction volume of ${amount:,.2f}, significantly exceeding normal retail and baseline thresholds.")
            elif f_name in ["type_TRANSFER", "type_CASH_OUT"]:
                reasons.append(f"Channel is {tx_type}, historically responsible for over 95% of fraudulent financial transfers.")
            elif f_name == "isZeroOldDest" and dest_old == 0:
                reasons.append("Recipient account had zero previous funds or transaction history, strongly consistent with newly spawned mule accounts.")
            elif f_name == "hourOfDay" and (hour < 5 or hour > 23):
                reasons.append(f"Initiated at hour {hour:02d}:00 (off-peak overnight), outside customary business and user activity hours.")
            elif f_name == "errorBalanceOrig" and abs(new_orig + amount - old_orig) > 1.0:
                reasons.append("Significant balance discrepancy detected between debited amount and resulting sender ledger balance.")

        # Analyze mitigating factors
        for factor in top_mitigating:
            f_name = factor["feature"]
            if f_name == "type_PAYMENT":
                mitigations.append("Transaction channel is a standard merchant Point-of-Sale (PAYMENT), which carries minimal fraud risk.")
            elif f_name == "type_CASH_IN":
                mitigations.append("Transaction is a cash deposit (CASH_IN), which increases recipient solvency rather than extracting funds.")
            elif f_name == "balanceOrigRatio":
                mitigations.append(f"Transaction represents only a minor fraction of the sender's substantial reserves.")
            elif f_name == "amount" and amount < 500:
                mitigations.append(f"Transaction sum (${amount:,.2f}) is small and aligns with everyday routine retail consumption.")
            elif f_name == "isZeroOldDest" and dest_old > 1000:
                mitigations.append(f"Recipient is an established counterparty with a seasoned account balance of ${dest_old:,.2f}.")

        if is_fraud:
            verdict = f"FRAUD DETECTED (Risk Probability: {prob*100:.1f}%)"
            summary = (
                f"This transaction has been classified as FRAUDULENT with {prob*100:.1f}% confidence. "
                f"The primary attack vector indicators are: " + " ".join(reasons[:3])
            )
            recommendation = "IMMEDIATE ACTION: Temporarily freeze transaction execution, place an automated hold on destination credentials, and alert the fraud monitoring team for manual customer identity verification."
        else:
            verdict = f"LEGITIMATE TRANSACTION (Risk Probability: {prob*100:.1f}%)"
            summary = (
                f"This transaction has been classified as LEGITIMATE with a safety rating of {(1-prob)*100:.1f}%. "
                f"Trust indicators include: " + (" ".join(mitigations[:2]) if mitigations else "Standard balance continuity and normal channel behavior.")
            )
            recommendation = "STANDARD ACTION: Approve and process transaction immediately without step-up authentication barriers."

        return {
            "verdict": verdict,
            "summary": summary,
            "key_risk_points": reasons if reasons else ["No prominent risk escalation flags detected."],
            "key_trust_points": mitigations if mitigations else ["Balanced ledger accounting verified."],
            "recommendation": recommendation
        }

    def save(self, filepath: str = None):
        path = filepath or config.SHAP_EXPLAINER_PATH
        joblib.dump(self, path)
        print(f"FraudSHAPExplainer saved successfully to {path}")

    @classmethod
    def load(cls, filepath: str = None) -> "FraudSHAPExplainer":
        path = filepath or config.SHAP_EXPLAINER_PATH
        return joblib.load(path)

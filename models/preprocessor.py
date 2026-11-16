import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from imblearn.over_sampling import SMOTE
import joblib
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))
import config

class FraudDataPreprocessor:
    """
    Handles data validation, feature engineering, missing values,
    categorical encoding, feature scaling, and class imbalance mitigation (SMOTE).
    """

    REQUIRED_COLUMNS = [
        "step", "type", "amount", "oldbalanceOrg", "newbalanceOrig",
        "oldbalanceDest", "newbalanceDest"
    ]

    NUMERICAL_FEATURES = [
        "step", "amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest",
        "errorBalanceOrig", "errorBalanceDest", "balanceOrigRatio", "balanceDestRatio",
        "hourOfDay"
    ]

    BINARY_FEATURES = [
        "isZeroOldOrig", "isZeroNewOrig", "isZeroOldDest", "isZeroNewDest"
    ]

    CATEGORICAL_COLUMNS = ["type"]
    ALL_TYPES = ["CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"]

    def __init__(self):
        self.scaler = StandardScaler()
        self.feature_names = []
        self.is_fitted = False

    def validate_dataframe(self, df: pd.DataFrame) -> tuple[bool, str]:
        """
        Validates structure, required fields, and data types of input transactions dataframe.
        """
        if not isinstance(df, pd.DataFrame):
            return False, "Input must be a valid pandas DataFrame."

        if df.empty:
            return False, "Dataset is empty."

        missing_cols = [col for col in self.REQUIRED_COLUMNS if col not in df.columns]
        if missing_cols:
            return False, f"Missing required columns: {', '.join(missing_cols)}"

        # Validate types
        for col in ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]:
            if not pd.api.types.is_numeric_dtype(df[col]):
                return False, f"Column '{col}' must contain numeric values."

        return True, "Validation successful."

    def validate_single_transaction(self, tx: dict) -> tuple[bool, str]:
        """
        Validates a single transaction dictionary.
        """
        if not isinstance(tx, dict):
            return False, "Transaction must be a JSON dictionary."

        missing_fields = [k for k in self.REQUIRED_COLUMNS if k not in tx]
        if missing_fields:
            return False, f"Missing required fields: {', '.join(missing_fields)}"

        try:
            amount = float(tx["amount"])
            if amount <= 0:
                return False, "Transaction amount must be strictly greater than 0."

            old_orig = float(tx["oldbalanceOrg"])
            new_orig = float(tx["newbalanceOrig"])
            old_dest = float(tx["oldbalanceDest"])
            new_dest = float(tx["newbalanceDest"])
            step = int(tx["step"])

            if step < 0:
                return False, "Step must be non-negative."
            if any(val < 0 for val in [old_orig, new_orig, old_dest, new_dest]):
                return False, "Balance fields cannot be negative."

            tx_type = str(tx["type"]).upper().strip()
            if tx_type not in self.ALL_TYPES:
                return False, f"Invalid transaction type '{tx_type}'. Supported: {', '.join(self.ALL_TYPES)}"

        except (ValueError, TypeError) as e:
            return False, f"Invalid data format in transaction: {str(e)}"

        return True, "Valid transaction."

    def engineer_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Derives critical domain features for fraud detection:
        - Origin & Destination balance reconciliation errors
        - Balance depletion / destination growth ratios
        - Zero balance indicators
        - Temporal hour of day
        - One-hot encoded transaction types
        """
        df = df.copy()

        # Handle missing values if any
        for col in self.REQUIRED_COLUMNS:
            if col != "type" and df[col].isnull().any():
                df[col] = df[col].fillna(0.0)
            elif col == "type" and df[col].isnull().any():
                df[col] = df[col].fillna("PAYMENT")

        # Balance discrepancies
        df["errorBalanceOrig"] = df["newbalanceOrig"] + df["amount"] - df["oldbalanceOrg"]
        df["errorBalanceDest"] = df["oldbalanceDest"] + df["amount"] - df["newbalanceDest"]

        # Ratios (safe division)
        df["balanceOrigRatio"] = np.clip(df["amount"] / (df["oldbalanceOrg"] + 1e-5), 0.0, 100.0)
        df["balanceDestRatio"] = np.clip(df["amount"] / (df["newbalanceDest"] + 1e-5), 0.0, 100.0)

        # Zero balance flags
        df["isZeroOldOrig"] = (df["oldbalanceOrg"] == 0).astype(int)
        df["isZeroNewOrig"] = (df["newbalanceOrig"] == 0).astype(int)
        df["isZeroOldDest"] = (df["oldbalanceDest"] == 0).astype(int)
        df["isZeroNewDest"] = (df["newbalanceDest"] == 0).astype(int)

        # Time feature
        df["hourOfDay"] = df["step"] % 24

        # Categorical one-hot encoding
        type_upper = df["type"].astype(str).str.upper().str.strip()
        for t in self.ALL_TYPES:
            df[f"type_{t}"] = (type_upper == t).astype(int)

        # Construct final ordered feature list
        type_cols = [f"type_{t}" for t in self.ALL_TYPES]
        engineered_cols = self.NUMERICAL_FEATURES + self.BINARY_FEATURES + type_cols

        return df[engineered_cols]

    def fit(self, df: pd.DataFrame):
        """
        Fits the scaler on training dataframe features.
        """
        valid, msg = self.validate_dataframe(df)
        if not valid:
            raise ValueError(msg)

        X_eng = self.engineer_features(df)
        self.feature_names = list(X_eng.columns)
        self.scaler.fit(X_eng[self.NUMERICAL_FEATURES])
        self.is_fitted = True
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Transforms input dataframe into scaled engineered features.
        """
        if not self.is_fitted:
            raise RuntimeError("FraudDataPreprocessor must be fitted before calling transform().")

        valid, msg = self.validate_dataframe(df)
        if not valid:
            raise ValueError(msg)

        X_eng = self.engineer_features(df)
        X_scaled = X_eng.copy()
        X_scaled[self.NUMERICAL_FEATURES] = self.scaler.transform(X_eng[self.NUMERICAL_FEATURES])
        return X_scaled

    def fit_transform(self, df: pd.DataFrame) -> pd.DataFrame:
        return self.fit(df).transform(df)

    def transform_single(self, tx: dict) -> pd.DataFrame:
        """
        Transforms a single transaction dictionary into a 1-row DataFrame ready for model prediction.
        """
        valid, msg = self.validate_single_transaction(tx)
        if not valid:
            raise ValueError(msg)

        df = pd.DataFrame([tx])
        return self.transform(df)

    def handle_imbalance(self, X: pd.DataFrame, y: pd.Series, random_state: int = 42):
        """
        Mitigates extreme class imbalance using SMOTE (Synthetic Minority Over-sampling Technique).
        """
        print(f"Applying SMOTE to handle imbalance: Original class distribution: {dict(pd.Series(y).value_counts())}")
        smote = SMOTE(random_state=random_state, sampling_strategy=0.25) # balance minority class to 25% of majority
        X_resampled, y_resampled = smote.fit_resample(X, y)
        print(f"Post-SMOTE class distribution: {dict(pd.Series(y_resampled).value_counts())}")
        return X_resampled, y_resampled

    def save(self, filepath: str = None):
        path = filepath or config.PREPROCESSOR_PATH
        joblib.dump(self, path)
        print(f"FraudDataPreprocessor saved successfully to {path}")

    @classmethod
    def load(cls, filepath: str = None) -> "FraudDataPreprocessor":
        path = filepath or config.PREPROCESSOR_PATH
        return joblib.load(path)

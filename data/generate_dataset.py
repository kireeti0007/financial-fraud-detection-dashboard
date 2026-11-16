import json
import numpy as np
import pandas as pd
from pathlib import Path
import sys

# Add parent directory to path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))
import config

def generate_financial_fraud_dataset(n_samples: int = 25000, fraud_ratio: float = 0.015, random_seed: int = 42):
    """
    Generates a realistic synthetic financial transactions dataset modeled
    after the benchmark PaySim mobile money dataset with authentic fraud mechanics.
    """
    np.random.seed(random_seed)
    n_fraud = int(n_samples * fraud_ratio)
    n_legit = n_samples - n_fraud

    records = []

    # 1. Generate Legitimate Transactions
    legit_types = ["PAYMENT", "CASH_OUT", "CASH_IN", "TRANSFER", "DEBIT"]
    legit_type_probs = [0.45, 0.25, 0.15, 0.12, 0.03]

    for i in range(n_legit):
        tx_type = np.random.choice(legit_types, p=legit_type_probs)
        step = int(np.random.randint(1, 744))  # 1 month of hourly steps
        hour = step % 24

        # Amount distribution depends on type
        if tx_type == "PAYMENT":
            amount = np.round(np.random.lognormal(mean=7.0, sigma=1.0), 2)  # ~$50 - $3,000
            old_orig = np.round(amount * np.random.uniform(1.2, 10.0) + np.random.uniform(100, 5000), 2)
            new_orig = np.round(old_orig - amount, 2)
            old_dest = 0.0  # Merchant balances often not recorded in payments
            new_dest = 0.0
            name_orig = f"C{np.random.randint(1000000, 9999999)}"
            name_dest = f"M{np.random.randint(1000000, 9999999)}"

        elif tx_type == "CASH_IN":
            amount = np.round(np.random.lognormal(mean=8.5, sigma=1.2), 2)  # ~$1,000 - $15,000
            old_orig = np.round(np.random.uniform(500, 25000), 2)
            new_orig = np.round(old_orig + amount, 2)
            old_dest = np.round(np.random.uniform(5000, 100000), 2)
            new_dest = np.round(max(0, old_dest - amount), 2)
            name_orig = f"C{np.random.randint(1000000, 9999999)}"
            name_dest = f"C{np.random.randint(1000000, 9999999)}"

        elif tx_type == "TRANSFER":
            amount = np.round(np.random.lognormal(mean=8.8, sigma=1.1), 2)  # ~$2,000 - $30,000
            old_orig = np.round(amount * np.random.uniform(1.5, 6.0) + np.random.uniform(500, 10000), 2)
            new_orig = np.round(old_orig - amount, 2)
            old_dest = np.round(np.random.uniform(1000, 50000), 2)
            new_dest = np.round(old_dest + amount, 2)
            name_orig = f"C{np.random.randint(1000000, 9999999)}"
            name_dest = f"C{np.random.randint(1000000, 9999999)}"

        elif tx_type == "CASH_OUT":
            amount = np.round(np.random.lognormal(mean=8.2, sigma=1.1), 2)  # ~$1,000 - $15,000
            old_orig = np.round(amount * np.random.uniform(1.1, 4.0), 2)
            new_orig = np.round(max(0.0, old_orig - amount), 2)
            old_dest = np.round(np.random.uniform(10000, 150000), 2)
            new_dest = np.round(old_dest + amount, 2)
            name_orig = f"C{np.random.randint(1000000, 9999999)}"
            name_dest = f"C{np.random.randint(1000000, 9999999)}"

        else:  # DEBIT
            amount = np.round(np.random.uniform(20, 3000), 2)
            old_orig = np.round(amount + np.random.uniform(200, 8000), 2)
            new_orig = np.round(old_orig - amount, 2)
            old_dest = np.round(np.random.uniform(1000, 30000), 2)
            new_dest = np.round(old_dest + amount, 2)
            name_orig = f"C{np.random.randint(1000000, 9999999)}"
            name_dest = f"C{np.random.randint(1000000, 9999999)}"

        # Legitimate transactions sometimes have balance discrepancies or zero out accounts (e.g., closing account)
        is_borderline_legit = (np.random.rand() < 0.02)
        if is_borderline_legit and tx_type in ["TRANSFER", "CASH_OUT"]:
            # Legitimate user emptying account to pay tuition/bills
            old_orig = amount
            new_orig = 0.0

        records.append({
            "step": step,
            "type": tx_type,
            "amount": amount,
            "nameOrig": name_orig,
            "oldbalanceOrg": old_orig,
            "newbalanceOrig": new_orig,
            "nameDest": name_dest,
            "oldbalanceDest": old_dest,
            "newbalanceDest": new_dest,
            "isFraud": 0,
            "isFlaggedFraud": 0
        })

    # 2. Generate Fraudulent Transactions (PaySim style: 99.8% in TRANSFER & CASH_OUT)
    fraud_types = ["TRANSFER", "CASH_OUT", "PAYMENT"]
    fraud_weights = [0.55, 0.40, 0.05]

    for j in range(n_fraud):
        tx_type = np.random.choice(fraud_types, p=fraud_weights)
        step = int(np.random.randint(1, 744))

        # Real fraud often targets large amounts or drains victim accounts, but some fraudsters use evasion techniques
        fraud_archetype = np.random.choice(
            ["drain_account", "large_wire", "mule_hop", "ghost_account", "evasive_partial"],
            p=[0.35, 0.25, 0.15, 0.10, 0.15]
        )

        if fraud_archetype == "drain_account":
            amount = np.round(np.random.uniform(25000, 500000), 2)
            old_orig = amount  # Drains 100% of balance
            new_orig = 0.0
            old_dest = 0.0     # Newly activated mule account
            new_dest = amount if tx_type == "TRANSFER" else 0.0

        elif fraud_archetype == "large_wire":
            amount = np.round(np.random.uniform(150000, 1800000), 2)
            old_orig = np.round(amount + np.random.uniform(100, 25000), 2)
            new_orig = np.round(old_orig - amount, 2)
            old_dest = np.round(np.random.uniform(0, 15000), 2)
            new_dest = np.round(old_dest + amount, 2)

        elif fraud_archetype == "mule_hop":
            amount = np.round(np.random.uniform(40000, 350000), 2)
            old_orig = amount
            new_orig = 0.0
            old_dest = 0.0
            new_dest = 0.0

        elif fraud_archetype == "evasive_partial":
            # Smart fraudster leaves small balance to mimic normal usage and avoid zero-balance heuristic
            old_orig = np.round(np.random.uniform(50000, 400000), 2)
            remainder = np.round(np.random.uniform(2000, 15000), 2)
            amount = np.round(old_orig - remainder, 2)
            new_orig = remainder
            old_dest = np.round(np.random.uniform(500, 10000), 2)
            new_dest = np.round(old_dest + amount, 2)

        else: # ghost_account
            amount = np.round(np.random.uniform(30000, 200000), 2)
            old_orig = np.round(np.random.uniform(100, 5000), 2)
            new_orig = 0.0
            old_dest = 0.0
            new_dest = amount

        is_flagged = 1 if amount > 200000 else 0

        name_orig = f"C{np.random.randint(1000000, 9999999)}"
        name_dest = f"C{np.random.randint(1000000, 9999999)}"

        records.append({
            "step": step,
            "type": tx_type,
            "amount": amount,
            "nameOrig": name_orig,
            "oldbalanceOrg": old_orig,
            "newbalanceOrig": new_orig,
            "nameDest": name_dest,
            "oldbalanceDest": old_dest,
            "newbalanceDest": new_dest,
            "isFraud": 1,
            "isFlaggedFraud": is_flagged
        })

    # Shuffle records
    df = pd.DataFrame(records)
    df = df.sample(frac=1.0, random_state=random_seed).reset_index(drop=True)

    # Split into train (80%) and test (20%) preserving class balance
    from sklearn.model_selection import train_test_split
    train_df, test_df = train_test_split(df, test_size=0.20, random_state=random_seed, stratify=df["isFraud"])

    # Save to disk
    train_df.to_csv(config.TRAIN_DATASET_PATH, index=False)
    test_df.to_csv(config.TEST_DATASET_PATH, index=False)

    print(f"Generated dataset successfully:")
    print(f" - Total samples: {len(df)}")
    print(f" - Train samples: {len(train_df)} (Frauds: {train_df['isFraud'].sum()}, {train_df['isFraud'].mean()*100:.2f}%)")
    print(f" - Test samples:  {len(test_df)} (Frauds: {test_df['isFraud'].sum()}, {test_df['isFraud'].mean()*100:.2f}%)")
    print(f" - Train path: {config.TRAIN_DATASET_PATH}")
    print(f" - Test path:  {config.TEST_DATASET_PATH}")

    # Generate test sample inputs for easy live UI testing
    sample_inputs = [
        {
            "id": "legit_coffee",
            "name": "Standard Coffee Shop POS Purchase",
            "description": "Routine small everyday payment to merchant during daytime hours.",
            "expected": "Legitimate (Low Risk)",
            "data": {
                "step": 14,
                "type": "PAYMENT",
                "amount": 42.50,
                "nameOrig": "C1948201",
                "oldbalanceOrg": 2450.00,
                "newbalanceOrig": 2407.50,
                "nameDest": "M9283741",
                "oldbalanceDest": 0.0,
                "newbalanceDest": 0.0
            }
        },
        {
            "id": "legit_salary",
            "name": "Monthly Salary Deposit (CASH_IN)",
            "description": "Legitimate payroll transfer into customer account during business hours.",
            "expected": "Legitimate (Low Risk)",
            "data": {
                "step": 10,
                "type": "CASH_IN",
                "amount": 4850.00,
                "nameOrig": "C5541092",
                "oldbalanceOrg": 3100.00,
                "newbalanceOrig": 7950.00,
                "nameDest": "C8839201",
                "oldbalanceDest": 45000.00,
                "newbalanceDest": 40150.00
            }
        },
        {
            "id": "fraud_drain",
            "name": "Account Liquidation Transfer (Compromised Account)",
            "description": "Attacker drains 100% of victim balance via wire transfer to fresh empty destination.",
            "expected": "Fraudulent (Critical Risk)",
            "data": {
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
        },
        {
            "id": "fraud_night_cashout",
            "name": "Late-Night Urgent ATM / Agent Cash-Out",
            "description": "High value cash withdrawal in middle of the night draining entire funds immediately.",
            "expected": "Fraudulent (High/Critical Risk)",
            "data": {
                "step": 2,
                "type": "CASH_OUT",
                "amount": 165000.00,
                "nameOrig": "C9981240",
                "oldbalanceOrg": 165000.00,
                "newbalanceOrig": 0.00,
                "nameDest": "C3391024",
                "oldbalanceDest": 0.00,
                "newbalanceDest": 0.00
            }
        },
        {
            "id": "borderline_transfer",
            "name": "Unusual Medium-Sized Transfer",
            "description": "Medium-to-high transfer amount with partial balance remainder, triggering manual step-up review.",
            "expected": "Medium / Elevated Risk",
            "data": {
                "step": 22,
                "type": "TRANSFER",
                "amount": 62000.00,
                "nameOrig": "C4421098",
                "oldbalanceOrg": 95000.00,
                "newbalanceOrig": 33000.00,
                "nameDest": "C7741029",
                "oldbalanceDest": 5000.00,
                "newbalanceDest": 67000.00
            }
        }
    ]

    with open(config.SAMPLE_INPUTS_PATH, "w") as f:
        json.dump(sample_inputs, f, indent=4)
    print(f"Saved pre-configured sample inputs to {config.SAMPLE_INPUTS_PATH}")

if __name__ == "__main__":
    generate_financial_fraud_dataset()

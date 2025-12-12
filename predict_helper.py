# predict_helper.py
# Small helper to go from UI payload -> model prediction

import os
from typing import Dict, Any

import joblib
import pandas as pd

try:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
except NameError:
    BASE_DIR = r"C:\Users\johnn\Documents\BMI 530\Backend"

# change to model_logreg.pkl if you want to use logistic regression instead
MODEL_PATH = os.path.join(BASE_DIR, "model_rf.pkl")

print("Loading model from:", MODEL_PATH)
model = joblib.load(MODEL_PATH)

NUMERIC_FEATURES = [
    "age_years",
    "gcs_motor",
    "alcohol_use_disorder",
    "cirrhosis",
    "congestive_heart_failure",
    "current_smoker",
    "currently_receiving_chemotherapy_for_cancer",
    "dementia",
    "diabetes_mellitus",
    "hypertension",
    "substance_abuse_disorder",
]

CATEGORICAL_FEATURES = [
    "sex",
    "trauma_level",
    "mechanism",
]

CONDITION_MAP = {
    "Alcohol Use Disorder": "alcohol_use_disorder",
    "Cirrhosis": "cirrhosis",
    "Congestive Heart Failure": "congestive_heart_failure",
    "CHF": "congestive_heart_failure",
    "Current Smoker": "current_smoker",
    "Receiving Chemotherapy for Cancer": "currently_receiving_chemotherapy_for_cancer",
    "Dementia": "dementia",
    "Diabetes Mellitus": "diabetes_mellitus",
    "Diabetes": "diabetes_mellitus",
    "Hypertension": "hypertension",
    "Substance Abuse Disorder": "substance_abuse_disorder",
    "Drug Use Disorder": "substance_abuse_disorder",
}

ALLOWED_SEX = {"Male", "Female"}
ALLOWED_TRAUMA_LEVEL = {"I", "II", "III", "IV"}

ALLOWED_MECHANISM = {
    "Fall",
    "Motor Vehicle Collision",
    "Motorcycle Crash",
    "Pedestrian Struck",
    "Firearm",
    "Stabbing",
    "Other",
}


def _validate_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    required_keys = [
        "age",
        "sex",
        "trauma_level",
        "mechanism",
        "gcs_motor",
        "conditions",
    ]
    for key in required_keys:
        if key not in payload:
            raise ValueError(f"Missing field: {key}")

    # age
    try:
        age = float(payload["age"])
    except ValueError:
        raise ValueError("Age must be numeric")
    if age < 0 or age > 120:
        raise ValueError("Age out of range")

    # gcs motor
    try:
        gcs_motor = int(payload["gcs_motor"])
    except ValueError:
        raise ValueError("GCS motor must be an integer")
    if gcs_motor < 1 or gcs_motor > 6:
        raise ValueError("GCS motor must be between 1 and 6")

    sex = str(payload["sex"]).strip().title()
    lvl = str(payload["trauma_level"]).strip().upper()
    mech = str(payload["mechanism"]).strip()

    if sex not in ALLOWED_SEX:
        raise ValueError("Invalid sex value")
    if lvl not in ALLOWED_TRAUMA_LEVEL:
        raise ValueError("Invalid trauma level code")
    if mech not in ALLOWED_MECHANISM:
        raise ValueError("Invalid mechanism")

    conds = payload["conditions"]
    if not isinstance(conds, list):
        raise ValueError("conditions must be a list")
    conds = [str(c).strip() for c in conds if str(c).strip()]

    return {
        "age": age,
        "sex": sex,
        "trauma_level": lvl,
        "mechanism": mech,
        "gcs_motor": gcs_motor,
        "conditions": conds,
    }


def _build_row(clean: Dict[str, Any]) -> pd.DataFrame:
    row = {col: 0 for col in NUMERIC_FEATURES}
    row["age_years"] = clean["age"]
    row["gcs_motor"] = clean["gcs_motor"]

    for cond in clean["conditions"]:
        if cond in CONDITION_MAP:
            col = CONDITION_MAP[cond]
            if col in row:
                row[col] = 1

    row["sex"] = clean["sex"]
    row["trauma_level"] = clean["trauma_level"]
    row["mechanism"] = clean["mechanism"]

    cols = NUMERIC_FEATURES + CATEGORICAL_FEATURES
    return pd.DataFrame([row], columns=cols)


def predict_from_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    clean = _validate_payload(payload)
    df_row = _build_row(clean)

    prob = model.predict_proba(df_row)[0, 1]
    label = int(prob >= 0.5)

    if prob < 0.15:
        risk = "low"
    elif prob < 0.30:
        risk = "moderate"
    else:
        risk = "high"

    return {
        "probability": float(prob),
        "label": label,
        "risk_category": risk,
    }


if __name__ == "__main__":
    test_payload = {
        "age": 70,
        "sex": "Male",
        "trauma_level": "III",
        "mechanism": "Motor Vehicle Collision",
        "gcs_motor": 3,
        "conditions": ["Hypertension", "Diabetes Mellitus"],
    }
    print(predict_from_payload(test_payload))

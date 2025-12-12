# train_backend_model.py
# Logistic regression model for trauma mortality

import os
import json
import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, roc_auc_score, confusion_matrix, classification_report
import joblib

CSV_DIR = r"C:\Users\johnn\Documents\BMI 530\CSV"
BACKEND_DIR = r"C:\Users\johnn\Documents\BMI 530\Backend"

DATA_PATH = os.path.join(CSV_DIR, "master_all.csv")
MODEL_PATH = os.path.join(BACKEND_DIR, "model_logreg.pkl")
META_PATH = os.path.join(BACKEND_DIR, "model_meta_logreg.json")

print("Reading:", DATA_PATH)
df = pd.read_csv(DATA_PATH)
print("Initial shape:", df.shape)

# target
if "mortality" not in df.columns:
    raise ValueError("mortality column not found")

df["mortality"] = pd.to_numeric(df["mortality"], errors="coerce")
ok = df["mortality"].isin([0, 1])
print("Dropping rows with invalid mortality:", (~ok).sum())
df = df[ok].copy()
df["mortality"] = df["mortality"].astype(int)

# required predictors
needed = ["age_years", "sex", "trauma_level", "mechanism", "gcs_motor"]
for col in needed:
    if col not in df.columns:
        raise ValueError(f"missing predictor: {col}")

df = df.dropna(subset=needed)
print("After dropping rows missing key fields:", df.shape)

# features
numeric_features = [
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

numeric_features = [c for c in numeric_features if c in df.columns]

categorical_features = ["sex", "trauma_level", "mechanism"]

print("Numeric features:", numeric_features)
print("Categorical features:", categorical_features)

X = df[numeric_features + categorical_features].copy()
y = df["mortality"]

print("NaNs per column before fill:")
print(X.isna().sum())

# fill numeric NAs (comorbidities -> 0, gcs_motor -> median)
for col in numeric_features:
    if col == "gcs_motor":
        med = X[col].median()
        X[col] = X[col].fillna(med)
    else:
        X[col] = X[col].fillna(0)

X = X.dropna(subset=categorical_features)
y = y.loc[X.index]

print("NaNs per column after fill:")
print(X.isna().sum())

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=42
)
print("Train:", X_train.shape, "Test:", X_test.shape)

# preprocessing + model
preproc = ColumnTransformer(
    transformers=[
        ("num", "passthrough", numeric_features),
        ("cat", OneHotEncoder(handle_unknown="ignore"), categorical_features),
    ]
)

log_reg = LogisticRegression(
    max_iter=1000,
    class_weight="balanced",
    solver="lbfgs",
)

clf = Pipeline(
    steps=[
        ("preprocess", preproc),
        ("model", log_reg),
    ]
)

print("Fitting logistic regression...")
clf.fit(X_train, y_train)

y_pred = clf.predict(X_test)
y_prob = clf.predict_proba(X_test)[:, 1]

acc = accuracy_score(y_test, y_pred)
try:
    auc = roc_auc_score(y_test, y_prob)
except ValueError:
    auc = float("nan")

print("\nLogistic regression with GCS motor")
print("Accuracy:", round(acc, 3))
print("ROC AUC:", round(auc, 3))
print("Confusion matrix:\n", confusion_matrix(y_test, y_pred))
print("\nClassification report:\n", classification_report(y_test, y_pred, digits=3))

print("Saving model to:", MODEL_PATH)
joblib.dump(clf, MODEL_PATH)

meta = {
    "numeric_features": numeric_features,
    "categorical_features": categorical_features,
    "target": "mortality",
    "model_type": "logistic_regression",
}

with open(META_PATH, "w") as f:
    json.dump(meta, f, indent=2)

print("Done.")

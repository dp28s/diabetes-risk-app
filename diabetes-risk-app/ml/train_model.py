"""Train and evaluate diabetes risk models on the Pima Indians dataset.

Run from project root:  python ml/train_model.py
Outputs: ml/models/diabetes_pipeline.joblib and ml/models/metrics.json
"""
import json, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (classification_report, confusion_matrix,
                             f1_score, precision_score, recall_score)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).parent))
from features import FEATURES, RAW_COLUMNS, ZERO_AS_MISSING  # noqa: E402

ROOT = Path(__file__).parent
DATA = ROOT / "data" / "pima-indians-diabetes.csv"
DATA_URL = "https://raw.githubusercontent.com/jbrownlee/Datasets/master/pima-indians-diabetes.data.csv"
MODEL_OUT = ROOT / "models" / "diabetes_pipeline.joblib"
METRICS_OUT = ROOT / "models" / "metrics.json"
SEED = 42
APP_THRESHOLD = 0.33  # same cutoff predict.py uses for "moderate" and above


def load_data() -> pd.DataFrame:
    if not DATA.exists():
        DATA.parent.mkdir(parents=True, exist_ok=True)
        print("Downloading dataset...")
        urllib.request.urlretrieve(DATA_URL, DATA)
    df = pd.read_csv(DATA, header=None, names=RAW_COLUMNS)
    df[ZERO_AS_MISSING] = df[ZERO_AS_MISSING].replace(0, np.nan)
    return df


def make_pipeline(model) -> Pipeline:
    # Imputer + scaler live inside the pipeline, so they are fit on training data only
    # and applied identically at prediction time.
    pre = ColumnTransformer([
        ("num", Pipeline([("impute", SimpleImputer(strategy="median")),
                          ("scale", StandardScaler())]), FEATURES)
    ])
    return Pipeline([("pre", pre), ("model", model)])


def evaluate(pipe, X_test, y_test, threshold=0.5) -> dict:
    proba = pipe.predict_proba(X_test)[:, 1]
    pred = (proba >= threshold).astype(int)
    return {
        "threshold": threshold,
        "precision": float(precision_score(y_test, pred)),
        "recall": float(recall_score(y_test, pred)),
        "f1": float(f1_score(y_test, pred)),
        "confusion_matrix": confusion_matrix(y_test, pred).tolist(),  # [[TN, FP],[FN, TP]]
        "report": classification_report(y_test, pred, output_dict=True),
    }


def main():
    df = load_data()
    print(f"Rows: {len(df)}  | Positive rate: {df['outcome'].mean():.3f}")
    print("Missing values per column after zero->NaN:\n", df[FEATURES].isna().sum().to_string())

    X, y = df[FEATURES], df["outcome"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=SEED)

    candidates = {
        "logistic_regression": make_pipeline(LogisticRegression(
            max_iter=1000, class_weight="balanced", random_state=SEED)),
        "random_forest": make_pipeline(RandomForestClassifier(
            n_estimators=300, min_samples_leaf=3, class_weight="balanced",
            random_state=SEED)),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    results, results_app, cv_f1 = {}, {}, {}
    for name, pipe in candidates.items():
        # Model choice uses cross-validation on TRAIN data only (test set stays untouched).
        cv_f1[name] = float(cross_val_score(pipe, X_train, y_train, cv=cv, scoring="f1").mean())
        pipe.fit(X_train, y_train)
        results[name] = evaluate(pipe, X_test, y_test)
        results_app[name] = evaluate(pipe, X_test, y_test, threshold=APP_THRESHOLD)
        r, ra = results[name], results_app[name]
        print(f"\n== {name} ==  CV F1 (train): {cv_f1[name]:.3f}")
        print(f"Test @0.50 -> precision {r['precision']:.3f} recall {r['recall']:.3f} f1 {r['f1']:.3f}")
        print("Confusion matrix [[TN, FP],[FN, TP]]:", r["confusion_matrix"])
        print(f"Test @{APP_THRESHOLD} (app cutoff) -> precision {ra['precision']:.3f} recall {ra['recall']:.3f} f1 {ra['f1']:.3f}")
        print("Confusion matrix [[TN, FP],[FN, TP]]:", ra["confusion_matrix"])

    chosen = max(cv_f1, key=cv_f1.get)
    print(f"\nSelected model (best CV F1 on training data): {chosen}")

    MODEL_OUT.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": candidates[chosen], "features": FEATURES, "algorithm": chosen}, MODEL_OUT)

    METRICS_OUT.write_text(json.dumps({
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset": "Pima Indians Diabetes (768 rows, adult women of Pima heritage)",
        "test_size": len(X_test), "selected": chosen,
        "cv_f1_train": cv_f1, "test_metrics": results,
        "test_metrics_at_app_threshold": results_app,
        "limitations": [
            "Small dataset; only adult females of Pima Indian heritage.",
            "Not clinically validated; educational estimate only.",
            "Zeros in glucose/BP/skin/insulin/BMI treated as missing; insulin and skin thickness have many missing values.",
        ],
    }, indent=2))
    print(f"Saved {MODEL_OUT} and {METRICS_OUT}")


if __name__ == "__main__":
    main()
"""Prediction helper used by the Flask API (Phase 3). Uses the same FEATURES as training."""
from pathlib import Path
import joblib
import pandas as pd
from features import FEATURES, BOUNDS

_bundle = None


def load_model(path):
    global _bundle
    _bundle = joblib.load(Path(path))
    assert _bundle["features"] == FEATURES, "Model/feature definition mismatch - retrain."
    return _bundle


def validate(data: dict) -> dict:
    clean, errors = {}, {}
    for f in FEATURES:
        lo, hi, required = BOUNDS[f]
        v = data.get(f)
        if v in (None, ""):
            if required:
                errors[f] = "required"
            clean[f] = float("nan")
            continue
        try:
            v = float(v)
        except (TypeError, ValueError):
            errors[f] = "must be a number"; continue
        if not lo <= v <= hi:
            errors[f] = f"must be between {lo} and {hi}"
        clean[f] = v
    if errors:
        raise ValueError(errors)
    return clean


def predict(data: dict) -> dict:
    clean = validate(data)
    X = pd.DataFrame([clean], columns=FEATURES)
    p = float(_bundle["pipeline"].predict_proba(X)[0, 1])
    level = "low" if p < 0.33 else "moderate" if p < 0.66 else "high"
    return {"probability": round(p, 4), "risk_level": level,
            "algorithm": _bundle["algorithm"],
            "disclaimer": "Estimate only, not a medical diagnosis."}

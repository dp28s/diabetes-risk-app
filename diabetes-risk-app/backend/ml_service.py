"""Loads the trained pipeline once and registers it in model_versions."""
import json, os, sys
from flask import current_app
from extensions import db
from models import ModelVersion

_ml = {"predict": None, "version_id": None}


def init_model(app):
    ml_dir = app.config["ML_DIR"]
    if ml_dir not in sys.path:
        sys.path.insert(0, ml_dir)
    path = app.config["MODEL_PATH"]
    if not os.path.exists(path):
        app.logger.warning("Model file missing. Run: python ml/train_model.py")
        _ml.update(predict=None, version_id=None)
        return
    import predict as ml_predict
    bundle = ml_predict.load_model(path)
    mv = ModelVersion.query.filter_by(is_active=True).first()
    if mv is None:
        metrics = None
        mp = app.config["METRICS_PATH"]
        if os.path.exists(mp):
            with open(mp) as f:
                metrics = json.load(f)
        mv = ModelVersion(version_label="v1-initial", algorithm=bundle["algorithm"],
                          file_path=os.path.relpath(path, app.config["ML_DIR"] + "/.."),
                          metrics_json=metrics, is_active=True)
        db.session.add(mv)
        db.session.commit()
    _ml.update(predict=ml_predict, version_id=mv.id)


def run_prediction(data):
    """Returns (clean_inputs, result, model_version_id). Raises ValueError(fields) on bad input."""
    if _ml["predict"] is None:
        raise RuntimeError("model_not_loaded")
    clean = _ml["predict"].validate(data)
    return clean, _ml["predict"].predict(data), _ml["version_id"]


def model_loaded():
    return _ml["predict"] is not None

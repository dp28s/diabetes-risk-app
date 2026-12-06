from flask import Blueprint, jsonify, g
from extensions import db
from models import (PatientProfile, HealthMeasurement, Prediction, FoodActivityLog, DietPlan,
                    Appointment, FollowupNote)
from security import audit, body, text, number, parse_date, roles_required
import ml_service

bp = Blueprint("patient", __name__, url_prefix="/api/patient")
DISCLAIMER = ("This result is an estimate from a machine learning model trained on a small educational "
              "dataset. It is not a medical diagnosis. Please consult a doctor for evaluation.")
# Every query below filters by g.user.id: a patient can never address another patient's rows.


@bp.get("/profile")
@roles_required("patient")
def get_profile():
    p = db.session.get(PatientProfile, g.user.id)
    return jsonify(user=g.user.to_dict(), profile=p.to_dict())


@bp.put("/profile")
@roles_required("patient")
def put_profile():
    d, errors = body(), {}
    p = db.session.get(PatientProfile, g.user.id)
    if "date_of_birth" in d and d["date_of_birth"]:
        v = parse_date(d["date_of_birth"], "date_of_birth", errors)
        if v: p.date_of_birth = v
    if "sex" in d:
        if d["sex"] in ("female", "male", "other", None): p.sex = d["sex"]
        else: errors["sex"] = "invalid"
    if "height_cm" in d:
        p.height_cm = number(d, "height_cm", 50, 250, errors)
    if "family_history_diabetes" in d:
        p.family_history_diabetes = bool(d["family_history_diabetes"])
    for k, n in (("phone", 20), ("medical_history", 3000), ("medications", 2000), ("food_preferences", 2000)):
        if k in d:
            setattr(p, k, text(d, k, n, errors=errors))
    if errors:
        db.session.rollback()
        return jsonify(error="validation", fields=errors), 400
    audit("patient_profile_update", "patient_profile", g.user.id)
    db.session.commit()
    return jsonify(profile=p.to_dict())


@bp.post("/predict")
@roles_required("patient")
def predict():
    try:
        clean, result, version_id = ml_service.run_prediction(body())
    except ValueError as e:
        return jsonify(error="validation", fields=e.args[0]), 400
    except RuntimeError:
        return jsonify(error="model_unavailable", message="Model not trained yet. Run python ml/train_model.py"), 503
    vals = {k: (None if v != v else v) for k, v in clean.items()}   # NaN -> None
    for k in ("pregnancies", "age"):
        vals[k] = int(vals[k])
    m = HealthMeasurement(patient_id=g.user.id, **vals)
    db.session.add(m)
    db.session.flush()
    pr = Prediction(patient_id=g.user.id, measurement_id=m.id, model_version_id=version_id,
                    probability=result["probability"], risk_level=result["risk_level"])
    db.session.add(pr)
    audit("prediction_created", "prediction", None, {"risk_level": result["risk_level"]})
    db.session.commit()
    return jsonify(prediction=pr.to_dict(), measurement=m.to_dict(), algorithm=result["algorithm"],
                   disclaimer=DISCLAIMER), 201


@bp.get("/predictions")
@roles_required("patient")
def predictions():
    rows = (db.session.query(Prediction, HealthMeasurement)
            .join(HealthMeasurement, HealthMeasurement.id == Prediction.measurement_id)
            .filter(Prediction.patient_id == g.user.id)
            .order_by(Prediction.created_at.desc()).all())
    return jsonify(predictions=[{**p.to_dict(), "inputs": m.to_dict()} for p, m in rows], disclaimer=DISCLAIMER)


@bp.get("/measurements")
@roles_required("patient")
def measurements():
    rows = HealthMeasurement.query.filter_by(patient_id=g.user.id).order_by(HealthMeasurement.recorded_at).all()
    return jsonify(measurements=[r.to_dict() for r in rows])


@bp.post("/logs")
@roles_required("patient")
def add_log():
    d, errors = body(), {}
    ld = parse_date(d.get("log_date"), "log_date", errors)
    log = FoodActivityLog(
        patient_id=g.user.id, log_date=ld, meal_details=text(d, "meal_details", 3000, errors=errors),
        walking_steps=number(d, "walking_steps", 0, 100000, errors, integer=True),
        exercise_minutes=number(d, "exercise_minutes", 0, 1440, errors, integer=True),
        sleep_hours=number(d, "sleep_hours", 0, 24, errors), notes=text(d, "notes", 2000, errors=errors))
    if errors:
        return jsonify(error="validation", fields=errors), 400
    db.session.add(log)
    db.session.commit()
    return jsonify(log=log.to_dict()), 201


@bp.get("/logs")
@roles_required("patient")
def logs():
    rows = FoodActivityLog.query.filter_by(patient_id=g.user.id).order_by(FoodActivityLog.log_date.desc()).all()
    return jsonify(logs=[r.to_dict() for r in rows])


@bp.get("/diet-plans")      # read-only: no write route exists for patients
@roles_required("patient")
def diet_plans():
    rows = DietPlan.query.filter(DietPlan.patient_id == g.user.id, DietPlan.status != "draft") \
        .order_by(DietPlan.created_at.desc()).all()
    return jsonify(diet_plans=[r.to_dict() for r in rows])


@bp.get("/appointments")
@roles_required("patient")
def appointments():
    rows = Appointment.query.filter_by(patient_id=g.user.id).order_by(Appointment.scheduled_at.desc()).all()
    return jsonify(appointments=[r.to_dict() for r in rows])


@bp.get("/notes")           # only notes the doctor chose to share
@roles_required("patient")
def notes():
    rows = FollowupNote.query.filter_by(patient_id=g.user.id, visible_to_patient=True) \
        .order_by(FollowupNote.created_at.desc()).all()
    return jsonify(notes=[r.to_dict() for r in rows])

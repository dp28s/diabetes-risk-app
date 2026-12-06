from datetime import datetime
from flask import Blueprint, jsonify, g, abort
from extensions import db
from models import (User, Assignment, PatientProfile, HealthMeasurement, Prediction, FoodActivityLog,
                    DietPlan, Appointment, FollowupNote, utcnow)
from security import audit, body, text, parse_dt, roles_required

bp = Blueprint("doctor", __name__, url_prefix="/api/doctor")


def assigned_patient(pid):
    """The ONLY way doctor routes reach a patient: joined through an active assignment.
    Unassigned and non-existent patients both give 404 (no information leak)."""
    p = (db.session.query(User).join(Assignment, Assignment.patient_id == User.id)
         .filter(User.id == pid, User.role == "patient", Assignment.doctor_id == g.user.id,
                 Assignment.ended_at.is_(None)).first())
    if p is None:
        abort(404)
    return p


@bp.errorhandler(404)
def nf(_e):
    return jsonify(error="not_found"), 404


@bp.get("/patients")
@roles_required("doctor")
def patients():
    rows = (db.session.query(User).join(Assignment, Assignment.patient_id == User.id)
            .filter(Assignment.doctor_id == g.user.id, Assignment.ended_at.is_(None)).order_by(User.full_name).all())
    return jsonify(patients=[{"id": u.id, "full_name": u.full_name, "email": u.email} for u in rows])


@bp.get("/patients/<int:pid>")
@roles_required("doctor")
def patient_detail(pid):
    p = assigned_patient(pid)
    audit("doctor_view_patient", "user", pid)
    db.session.commit()
    q = lambda M, order: M.query.filter_by(patient_id=pid).order_by(order).all()
    preds = (db.session.query(Prediction, HealthMeasurement)
             .join(HealthMeasurement, HealthMeasurement.id == Prediction.measurement_id)
             .filter(Prediction.patient_id == pid).order_by(Prediction.created_at.desc()).all())
    return jsonify(
        patient={"id": p.id, "full_name": p.full_name, "email": p.email},
        profile=db.session.get(PatientProfile, pid).to_dict(),
        measurements=[m.to_dict() for m in q(HealthMeasurement, HealthMeasurement.recorded_at)],
        predictions=[{**a.to_dict(), "inputs": b.to_dict()} for a, b in preds],
        logs=[l.to_dict() for l in q(FoodActivityLog, FoodActivityLog.log_date.desc())],
        diet_plans=[d.to_dict() for d in q(DietPlan, DietPlan.created_at.desc())],
        notes=[n.to_dict() for n in q(FollowupNote, FollowupNote.created_at.desc())],
        appointments=[a.to_dict() for a in q(Appointment, Appointment.scheduled_at.desc())])



@bp.post("/patients/<int:pid>/diet-plans")
@roles_required("doctor")
def create_plan(pid):
    assigned_patient(pid)
    d, errors = body(), {}
    plan = DietPlan(patient_id=pid, doctor_id=g.user.id, title=text(d, "title", 150, True, errors),
                    meal_suggestions=text(d, "meal_suggestions", 5000, True, errors),
                    precautions=text(d, "precautions", 3000, errors=errors),
                    lifestyle_recommendations=text(d, "lifestyle_recommendations", 3000, errors=errors))
    if errors:
        return jsonify(error="validation", fields=errors), 400
    DietPlan.query.filter_by(patient_id=pid, status="active").update({"status": "archived"})
    db.session.add(plan)
    db.session.flush()
    audit("diet_plan_create", "diet_plan", plan.id, {"patient_id": pid})
    db.session.commit()
    return jsonify(diet_plan=plan.to_dict()), 201


@bp.put("/patients/<int:pid>/diet-plans/<int:plan_id>")
@roles_required("doctor")
def update_plan(pid, plan_id):
    """Updating = archive the old plan, store a new version (history is preserved)."""
    assigned_patient(pid)
    old = DietPlan.query.filter_by(id=plan_id, patient_id=pid).first_or_404()
    d, errors = body(), {}
    new = DietPlan(patient_id=pid, doctor_id=g.user.id, version=old.version + 1,
                   title=text(d, "title", 150, False, errors) or old.title,
                   meal_suggestions=text(d, "meal_suggestions", 5000, False, errors) or old.meal_suggestions,
                   precautions=text(d, "precautions", 3000, errors=errors) if "precautions" in d else old.precautions,
                   lifestyle_recommendations=text(d, "lifestyle_recommendations", 3000, errors=errors)
                   if "lifestyle_recommendations" in d else old.lifestyle_recommendations)
    if errors:
        return jsonify(error="validation", fields=errors), 400
    old.status = "archived"
    db.session.add(new)
    db.session.flush()
    audit("diet_plan_update", "diet_plan", new.id, {"patient_id": pid, "previous": old.id})
    db.session.commit()
    return jsonify(diet_plan=new.to_dict()), 201


@bp.post("/patients/<int:pid>/notes")
@roles_required("doctor")
def add_note(pid):
    assigned_patient(pid)
    d, errors = body(), {}
    ntype = d.get("note_type", "observation")
    if ntype not in ("observation", "progress", "followup", "care_plan"):
        errors["note_type"] = "invalid"
    note = FollowupNote(patient_id=pid, doctor_id=g.user.id, note_type=ntype,
                        note=text(d, "note", 5000, True, errors),
                        visible_to_patient=bool(d.get("visible_to_patient", False)))
    if errors:
        return jsonify(error="validation", fields=errors), 400
    db.session.add(note)
    db.session.flush()
    audit("note_create", "followup_note", note.id, {"patient_id": pid})
    db.session.commit()
    return jsonify(note=note.to_dict()), 201


@bp.get("/appointments")
@roles_required("doctor")
def appointments():
    rows = (db.session.query(Appointment, User).join(User, User.id == Appointment.patient_id)
            .join(Assignment, (Assignment.patient_id == Appointment.patient_id) & Assignment.ended_at.is_(None)
                  & (Assignment.doctor_id == g.user.id))
            .filter(Appointment.doctor_id == g.user.id).order_by(Appointment.scheduled_at.desc()).all())
    return jsonify(appointments=[{**a.to_dict(), "patient_name": u.full_name} for a, u in rows])


@bp.post("/patients/<int:pid>/appointments")
@roles_required("doctor")
def create_appt(pid):
    assigned_patient(pid)
    d, errors = body(), {}
    when = parse_dt(d.get("scheduled_at"), "scheduled_at", errors)
    if when and when < utcnow().replace(microsecond=0) - __import__("datetime").timedelta(minutes=1):
        errors["scheduled_at"] = "must be in the future"
    a = Appointment(patient_id=pid, doctor_id=g.user.id, scheduled_at=when,
                    reason=text(d, "reason", 255, True, errors),
                    followup_instructions=text(d, "followup_instructions", 3000, errors=errors))
    if errors:
        return jsonify(error="validation", fields=errors), 400
    db.session.add(a)
    db.session.flush()
    audit("appointment_create", "appointment", a.id, {"patient_id": pid})
    db.session.commit()
    return jsonify(appointment=a.to_dict()), 201


@bp.put("/appointments/<int:aid>")
@roles_required("doctor")
def update_appt(aid):
    a = Appointment.query.filter_by(id=aid, doctor_id=g.user.id).first_or_404()
    assigned_patient(a.patient_id)          # must still be this doctor's patient
    d, errors = body(), {}
    if "scheduled_at" in d:
        w = parse_dt(d["scheduled_at"], "scheduled_at", errors)
        if w: a.scheduled_at = w
    if "reason" in d:
        r = text(d, "reason", 255, True, errors)
        if r: a.reason = r
    if "status" in d:
        if d["status"] in ("upcoming", "completed", "cancelled"): a.status = d["status"]
        else: errors["status"] = "invalid"
    if "followup_instructions" in d:
        a.followup_instructions = text(d, "followup_instructions", 3000, errors=errors)
    if errors:
        db.session.rollback()
        return jsonify(error="validation", fields=errors), 400
    audit("appointment_update", "appointment", a.id)
    db.session.commit()
    return jsonify(appointment=a.to_dict())

from flask import Blueprint, jsonify, g, request
from sqlalchemy import func, text as sql_text
from extensions import db
from models import (User, Assignment, Appointment, Prediction, AuditLog, ModelVersion, utcnow)
from security import audit, body, roles_required
import ml_service

bp = Blueprint("admin", __name__, url_prefix="/api/admin")
# Admin manages accounts/assignments/system. There are deliberately NO routes that return a
# patient's clinical data (measurements, predictions, logs, notes) to the admin.


@bp.get("/users")
@roles_required("admin")
def users():
    q = User.query
    if request.args.get("role") in ("patient", "doctor", "admin"):
        q = q.filter_by(role=request.args["role"])
    if request.args.get("status") in ("pending", "active", "deactivated", "suspended"):
        q = q.filter_by(status=request.args["status"])
    return jsonify(users=[u.to_dict() for u in q.order_by(User.created_at.desc()).all()])


@bp.put("/users/<int:uid>/status")
@roles_required("admin")
def set_status(uid):
    u = db.session.get(User, uid)
    if u is None:
        return jsonify(error="not_found"), 404
    status = body().get("status")
    if status not in ("active", "deactivated", "suspended"):
        return jsonify(error="validation", fields={"status": "invalid"}), 400
    if u.id == g.user.id:
        return jsonify(error="cannot_change_own_status"), 400
    old, u.status = u.status, status
    if status == "active":
        u.failed_logins = 0          # also unlocks a locked account
    audit("admin_set_status", "user", uid, {"from": old, "to": status})
    db.session.commit()
    return jsonify(user=u.to_dict())


@bp.post("/assignments")
@roles_required("admin")
def assign():
    d = body()
    try:
        pid, did = int(d.get("patient_id")), int(d.get("doctor_id"))
    except (TypeError, ValueError):
        return jsonify(error="validation", fields={"patient_id": "required", "doctor_id": "required"}), 400
    patient, doctor = db.session.get(User, pid), db.session.get(User, did)
    if not patient or patient.role != "patient" or not doctor or doctor.role != "doctor" or doctor.status != "active":
        return jsonify(error="validation", message="Need an existing patient and an ACTIVE doctor"), 400
    Assignment.query.filter(Assignment.patient_id == pid, Assignment.ended_at.is_(None)).update({"ended_at": utcnow()})
    a = Assignment(patient_id=pid, doctor_id=did, assigned_by=g.user.id)
    db.session.add(a)
    db.session.flush()
    audit("admin_assign", "assignment", a.id, {"patient_id": pid, "doctor_id": did})
    db.session.commit()
    return jsonify(assignment=a.to_dict()), 201


@bp.get("/assignments")
@roles_required("admin")
def assignments():
    P, D = db.aliased(User), db.aliased(User)
    rows = (db.session.query(Assignment, P.full_name, D.full_name)
            .join(P, P.id == Assignment.patient_id).join(D, D.id == Assignment.doctor_id)
            .filter(Assignment.ended_at.is_(None)).all())
    return jsonify(assignments=[{**a.to_dict(), "patient_name": p, "doctor_name": d} for a, p, d in rows])


@bp.get("/stats")
@roles_required("admin")
def stats():
    cnt = lambda q: q.scalar() or 0
    now = utcnow()
    return jsonify(
        total_patients=cnt(db.session.query(func.count(User.id)).filter_by(role="patient")),
        total_doctors=cnt(db.session.query(func.count(User.id)).filter_by(role="doctor")),
        pending_accounts=cnt(db.session.query(func.count(User.id)).filter_by(status="pending")),
        total_appointments=cnt(db.session.query(func.count(Appointment.id))),
        upcoming_appointments=cnt(db.session.query(func.count(Appointment.id)).filter(
            Appointment.status == "upcoming", Appointment.scheduled_at >= now)),
        completed_appointments=cnt(db.session.query(func.count(Appointment.id)).filter_by(status="completed")),
        total_risk_assessments=cnt(db.session.query(func.count(Prediction.id))),
        audit_events=cnt(db.session.query(func.count(AuditLog.id))))


@bp.get("/audit-logs")
@roles_required("admin")
def audit_logs():
    limit = min(int(request.args.get("limit", 100) or 100), 500)
    q = AuditLog.query
    if request.args.get("action"):
        q = q.filter_by(action=request.args["action"])
    return jsonify(logs=[l.to_dict() for l in q.order_by(AuditLog.id.desc()).limit(limit).all()])


@bp.get("/system-status")
@roles_required("admin")
def system_status():
    try:
        db.session.execute(sql_text("SELECT 1")); db_ok = True
    except Exception:
        db_ok = False
    return jsonify(backend="ok", database="ok" if db_ok else "down",
                   model="loaded" if ml_service.model_loaded() else "missing")


@bp.get("/models")
@roles_required("admin")
def models():
    return jsonify(models=[m.to_dict() for m in ModelVersion.query.order_by(ModelVersion.id.desc()).all()])


@bp.put("/models/<int:mid>/activate")
@roles_required("admin")
def activate_model(mid):
    """Marks a registered version active. (File upload workflow comes in a later phase.)"""
    m = db.session.get(ModelVersion, mid)
    if m is None:
        return jsonify(error="not_found"), 404
    ModelVersion.query.update({"is_active": False})
    m.is_active = True
    audit("admin_activate_model", "model_version", mid)
    db.session.commit()
    return jsonify(model=m.to_dict())

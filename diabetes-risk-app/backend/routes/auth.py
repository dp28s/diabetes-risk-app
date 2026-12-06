from flask import Blueprint, jsonify, g
from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash, check_password_hash
from flask import current_app
from extensions import db
from models import User, PatientProfile, DoctorProfile, utcnow
from security import (audit, body, text, roles_required, strong_password, EMAIL_RE)

bp = Blueprint("auth", __name__, url_prefix="/api/auth")
LANGS = {"en", "hi", "kn"}
# Dummy hash so login timing is similar whether or not the email exists
_DUMMY = generate_password_hash("not-a-real-password")


@bp.post("/register")
def register():
    d, errors = body(), {}
    email = (text(d, "email", 255, True, errors) or "").lower()
    name = text(d, "full_name", 150, True, errors)
    role = d.get("role", "patient")
    if email and not EMAIL_RE.match(email):
        errors["email"] = "invalid email"
    if role not in ("patient", "doctor"):
        errors["role"] = "must be patient or doctor"   # admins cannot self-register
    if not strong_password(d.get("password")):
        errors["password"] = "min 8 characters with letters and digits"
    if errors:
        return jsonify(error="validation", fields=errors), 400
    if User.query.filter_by(email=email).first():
        return jsonify(error="validation", fields={"email": "already registered"}), 409
    # Patients are active at once; doctors need admin approval.
    u = User(email=email, full_name=name, role=role, password_hash=generate_password_hash(d["password"]),
             status="active" if role == "patient" else "pending")
    db.session.add(u)
    db.session.flush()
    db.session.add(PatientProfile(user_id=u.id) if role == "patient" else DoctorProfile(user_id=u.id))
    audit("register", "user", u.id, {"role": role}, actor_id=u.id)
    db.session.commit()
    msg = "Registered. You can log in." if role == "patient" else "Registered. An admin must approve your account."
    return jsonify(message=msg), 201


@bp.post("/login")
def login():
    d = body()
    email = str(d.get("email", "")).lower().strip()
    pw = str(d.get("password", ""))
    u = User.query.filter_by(email=email).first()
    max_fail = current_app.config["MAX_FAILED_LOGINS"]
    if u is None:
        check_password_hash(_DUMMY, pw)
        return jsonify(error="invalid_credentials"), 401
    if u.failed_logins >= max_fail:
        audit("login_locked", "user", u.id, actor_id=u.id); db.session.commit()
        return jsonify(error="account_locked", message="Too many failed attempts. Contact an admin."), 423
    if not check_password_hash(u.password_hash, pw):
        u.failed_logins += 1
        audit("login_failed", "user", u.id, actor_id=u.id); db.session.commit()
        return jsonify(error="invalid_credentials"), 401
    if u.status != "active":
        return jsonify(error="account_" + u.status), 403
    u.failed_logins = 0
    u.last_login_at = utcnow()
    audit("login", "user", u.id, actor_id=u.id)
    db.session.commit()
    token = create_access_token(identity=str(u.id), additional_claims={"role": u.role})
    return jsonify(access_token=token, user=u.to_dict())


@bp.get("/me")
@roles_required("patient", "doctor", "admin")
def me():
    return jsonify(user=g.user.to_dict())


@bp.put("/me")
@roles_required("patient", "doctor", "admin")
def update_me():
    d, errors = body(), {}
    if "full_name" in d:
        n = text(d, "full_name", 150, True, errors)
        if n: g.user.full_name = n
    if "preferred_language" in d:
        if d["preferred_language"] in LANGS: g.user.preferred_language = d["preferred_language"]
        else: errors["preferred_language"] = "unsupported language"
    if errors:
        return jsonify(error="validation", fields=errors), 400
    db.session.commit()
    return jsonify(user=g.user.to_dict())

import re
from datetime import datetime, date
from functools import wraps
from flask import g, jsonify, request
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from extensions import db
from models import User, AuditLog


def audit(action, entity_type=None, entity_id=None, details=None, actor_id=None):
    """Adds an audit row to the session; the caller commits."""
    if actor_id is None and getattr(g, "user", None) is not None:
        actor_id = g.user.id
    db.session.add(AuditLog(actor_user_id=actor_id, action=action, entity_type=entity_type,
                            entity_id=entity_id, ip_address=request.remote_addr, details=details))


def roles_required(*roles):
    """Authenticates the JWT, re-loads the user from the DB (so suspended accounts are blocked
    immediately) and enforces the role."""
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            verify_jwt_in_request()
            user = db.session.get(User, int(get_jwt_identity()))
            if user is None or user.status != "active":
                return jsonify(error="account_inactive"), 403
            if user.role not in roles:
                audit("access_denied", details={"path": request.path, "role": user.role}, actor_id=user.id)
                db.session.commit()
                return jsonify(error="forbidden"), 403
            g.user = user
            return fn(*a, **kw)
        return wrapper
    return deco


def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


class ValidationError(Exception):
    def __init__(self, fields):
        self.fields = fields


def text(data, key, maxlen=2000, required=False, errors=None):
    v = data.get(key)
    if v is None or (isinstance(v, str) and not v.strip()):
        if required and errors is not None:
            errors[key] = "required"
        return None
    if not isinstance(v, str):
        errors[key] = "must be text"; return None
    if len(v) > maxlen:
        errors[key] = f"max {maxlen} characters"; return None
    return v.strip()


def number(data, key, lo, hi, errors, integer=False, required=False):
    v = data.get(key)
    if v in (None, ""):
        if required:
            errors[key] = "required"
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        errors[key] = "must be a number"; return None
    if not lo <= v <= hi:
        errors[key] = f"must be between {lo} and {hi}"; return None
    return int(v) if integer else v


def parse_dt(v, key, errors):
    try:
        return datetime.fromisoformat(str(v))
    except (TypeError, ValueError):
        errors[key] = "invalid date-time (use YYYY-MM-DDTHH:MM)"; return None


def parse_date(v, key, errors):
    try:
        return date.fromisoformat(str(v))
    except (TypeError, ValueError):
        errors[key] = "invalid date (use YYYY-MM-DD)"; return None


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def strong_password(p):
    return isinstance(p, str) and len(p) >= 8 and re.search(r"[A-Za-z]", p) and re.search(r"\d", p)

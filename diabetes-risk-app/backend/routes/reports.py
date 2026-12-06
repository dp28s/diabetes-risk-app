"""Review reports: snapshot + PDF + QR code, with login-gated access and optional expiring share links."""
import base64, hashlib, io, secrets, time
from collections import deque
from datetime import timedelta
from xml.sax.saxutils import escape
from flask import Blueprint, Response, current_app, g, jsonify, request
from extensions import db
from models import (Appointment, Assignment, DietPlan, FollowupNote, HealthMeasurement, Prediction,
                    ReportShareToken, ReviewReport, User, utcnow)
from security import audit, body, roles_required, text
from routes.doctor import assigned_patient
from routes.patient import DISCLAIMER

bp = Blueprint("reports", __name__, url_prefix="/api")
_h = lambda t: hashlib.sha256(t.encode()).hexdigest()


# ---------- helpers ----------
def can_view(report, user):
    if user.role == "patient":
        return report.patient_id == user.id
    if user.role == "doctor":   # only the patient's CURRENT doctor
        return db.session.query(Assignment.id).filter(
            Assignment.patient_id == report.patient_id, Assignment.doctor_id == user.id,
            Assignment.ended_at.is_(None)).first() is not None
    return False


def build_snapshot(appt, summary):
    pat, doc = db.session.get(User, appt.patient_id), db.session.get(User, appt.doctor_id)
    m = HealthMeasurement.query.filter_by(patient_id=appt.patient_id).order_by(
        HealthMeasurement.recorded_at.desc(), HealthMeasurement.id.desc()).first()
    pr = Prediction.query.filter_by(patient_id=appt.patient_id).order_by(Prediction.created_at.desc(), Prediction.id.desc()).first()
    plan = DietPlan.query.filter_by(patient_id=appt.patient_id, status="active").first()
    notes = FollowupNote.query.filter_by(patient_id=appt.patient_id, visible_to_patient=True) \
        .order_by(FollowupNote.created_at.desc()).limit(5).all()
    meas = None
    if m:
        meas = {k: v for k, v in m.to_dict().items() if k not in ("id", "patient_id", "weight_kg")}
    return {
        "patient": {"name": pat.full_name}, "doctor": {"name": doc.full_name},
        "appointment": {"id": appt.id, "scheduled_at": appt.scheduled_at.isoformat(), "reason": appt.reason,
                        "followup_instructions": appt.followup_instructions},
        "doctor_summary": summary, "measurement": meas,
        "prediction": pr and {"probability": float(pr.probability), "risk_level": pr.risk_level,
                              "created_at": pr.created_at.isoformat()},
        "diet_plan": plan and {"title": plan.title, "version": plan.version, "meal_suggestions": plan.meal_suggestions,
                               "precautions": plan.precautions, "lifestyle_recommendations": plan.lifestyle_recommendations},
        "shared_notes": [{"created_at": n.created_at.isoformat(), "note_type": n.note_type, "note": n.note} for n in notes],
        "disclaimer": DISCLAIMER,
    }


def create_report(appt, summary=None):
    r = ReviewReport(appointment_id=appt.id, patient_id=appt.patient_id, doctor_id=appt.doctor_id,
                     public_id=secrets.token_urlsafe(16), snapshot_json=build_snapshot(appt, summary))
    db.session.add(r)
    return r


def report_url(r):
    return f"{current_app.config['FRONTEND_BASE_URL']}/report/{r.public_id}"


def qr_png(url):
    import qrcode
    buf = io.BytesIO()
    qrcode.make(url, box_size=8, border=2).save(buf, format="PNG")
    return buf.getvalue()


def payload(r):
    url = report_url(r)
    return {"id": r.id, "public_id": r.public_id, "created_at": r.created_at.isoformat(),
            "appointment_id": r.appointment_id, "snapshot": r.snapshot_json, "url": url,
            "qr_png": "data:image/png;base64," + base64.b64encode(qr_png(url)).decode()}


def make_pdf(r):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    s = r.snapshot_json
    ss = getSampleStyleSheet()
    H = ParagraphStyle("H", parent=ss["Heading2"], textColor=colors.HexColor("#006652"), spaceBefore=10, spaceAfter=4)
    B = ParagraphStyle("B", parent=ss["BodyText"], leading=14)
    P = lambda t, st=B: Paragraph(escape(str(t or "—")).replace("\n", "<br/>"), st)
    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=18*mm, rightMargin=18*mm, topMargin=16*mm, bottomMargin=16*mm,
                            title="Review report", author="GlucoGuard")
    a = s["appointment"]
    st = [Paragraph("Review report", ss["Title"]),
          P(f"Patient: {s['patient']['name']}   |   Doctor: {s['doctor']['name']}"),
          P(f"Review date: {a['scheduled_at'].replace('T', ' ')[:16]}   |   Reason: {a['reason']}")]
    st += [Paragraph("Diabetes risk estimate", H)]
    if s["prediction"]:
        p = s["prediction"]
        st.append(P(f"{round(p['probability'] * 100)}% estimated risk ({p['risk_level']}), calculated {p['created_at'][:16].replace('T', ' ')} UTC"))
    else:
        st.append(P("No risk estimate recorded."))
    if s["measurement"]:
        mm_ = s["measurement"]
        rows = [["Glucose", "Blood pressure", "BMI", "Insulin", "Age"],
                [mm_.get(k) if mm_.get(k) is not None else "—" for k in ("glucose", "blood_pressure", "bmi", "insulin", "age")]]
        t = Table(rows, hAlign="LEFT")
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e4f3ef")), ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#c9d6d3")),
                               ("FONTSIZE", (0, 0), (-1, -1), 9), ("PADDING", (0, 0), (-1, -1), 6)]))
        st += [Spacer(1, 4), t]
    st += [Paragraph("Doctor's review summary", H), P(s.get("doctor_summary"))]
    st += [Paragraph("Follow-up instructions", H), P(a.get("followup_instructions"))]
    if s["diet_plan"]:
        d = s["diet_plan"]
        st += [Paragraph(f"Diet plan: {escape(d['title'])} (v{d['version']})", H), P(d["meal_suggestions"])]
        if d["precautions"]: st += [Paragraph("Precautions", H), P(d["precautions"])]
        if d["lifestyle_recommendations"]: st += [Paragraph("Lifestyle", H), P(d["lifestyle_recommendations"])]
    for n in s["shared_notes"][:3]:
        st += [Paragraph("Doctor note", H), P(n["note"])]
    st += [Spacer(1, 10), Image(io.BytesIO(qr_png(report_url(r))), 30*mm, 30*mm),
           P("Scan to open this report online (sign-in required).", ParagraphStyle("s", parent=B, fontSize=8)),
           Spacer(1, 6), P(s["disclaimer"], ParagraphStyle("d", parent=B, fontSize=8, textColor=colors.HexColor("#5f716c")))]
    doc.build(st)
    return out.getvalue()


def _load_visible(rid=None, public_id=None, action="report_view"):
    q = ReviewReport.query.filter_by(id=rid) if rid is not None else ReviewReport.query.filter_by(public_id=public_id)
    r = q.first()
    if r is None or not can_view(r, g.user):
        audit(action + "_denied", "review_report", r.id if r else None, {"identifier": rid or public_id[:6] + "…"})
        db.session.commit()
        return None
    audit(action, "review_report", r.id)
    db.session.commit()
    return r


# ---------- doctor: create ----------
@bp.post("/doctor/appointments/<int:aid>/report")
@roles_required("doctor")
def create_report_route(aid):
    a = Appointment.query.filter_by(id=aid, doctor_id=g.user.id).first_or_404()
    assigned_patient(a.patient_id)
    if a.status == "cancelled":
        return jsonify(error="validation", message="Cancelled appointments cannot have a report."), 409
    existing = ReviewReport.query.filter_by(appointment_id=aid).first()
    if existing:
        return jsonify(error="report_exists", report_id=existing.id), 409
    errors = {}
    summary = text(body(), "summary", 3000, False, errors)
    if errors:
        return jsonify(error="validation", fields=errors), 400
    a.status = "completed"            # a review that has a report has taken place
    r = create_report(a, summary)
    db.session.flush()
    audit("report_create", "review_report", r.id, {"patient_id": a.patient_id})
    db.session.commit()
    return jsonify(report=payload(r)), 201


@bp.get("/doctor/patients/<int:pid>/reports")
@roles_required("doctor")
def doctor_reports(pid):
    assigned_patient(pid)
    rows = ReviewReport.query.filter_by(patient_id=pid).order_by(ReviewReport.created_at.desc()).all()
    return jsonify(reports=[_light(r) for r in rows])


def _light(r):
    s = r.snapshot_json
    return {"id": r.id, "created_at": r.created_at.isoformat(), "reason": s["appointment"]["reason"],
            "scheduled_at": s["appointment"]["scheduled_at"], "doctor_name": s["doctor"]["name"],
            "risk_level": (s["prediction"] or {}).get("risk_level")}


# ---------- patient + doctor: read ----------
@bp.get("/patient/reports")
@roles_required("patient")
def patient_reports():
    rows = ReviewReport.query.filter_by(patient_id=g.user.id).order_by(ReviewReport.created_at.desc()).all()
    return jsonify(reports=[_light(r) for r in rows])


@bp.get("/reports/<int:rid>")
@roles_required("patient", "doctor")
def get_report(rid):
    r = _load_visible(rid=rid)
    return (jsonify(report=payload(r)), 200) if r else (jsonify(error="not_found"), 404)


@bp.get("/reports/scan/<public_id>")
@roles_required("patient", "doctor")
def scan_report(public_id):
    r = _load_visible(public_id=public_id[:64], action="report_scan")
    return (jsonify(report=payload(r)), 200) if r else (jsonify(error="not_found"), 404)


@bp.get("/reports/<int:rid>/pdf")
@roles_required("patient", "doctor")
def report_pdf(rid):
    r = _load_visible(rid=rid, action="report_pdf")
    if not r:
        return jsonify(error="not_found"), 404
    return Response(make_pdf(r), mimetype="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="review-report-{r.id}.pdf"'})


# ---------- patient: temporary share links ----------
def _own_report(rid):
    return ReviewReport.query.filter_by(id=rid, patient_id=g.user.id).first_or_404()


@bp.post("/patient/reports/<int:rid>/share")
@roles_required("patient")
def create_share(rid):
    r = _own_report(rid)
    try:
        hours = int(body().get("hours", 24))
    except (TypeError, ValueError):
        hours = 0
    if not 1 <= hours <= 72:
        return jsonify(error="validation", fields={"hours": "must be between 1 and 72"}), 400
    active = ReportShareToken.query.filter(ReportShareToken.report_id == r.id, ReportShareToken.revoked.is_(False),
                                           ReportShareToken.expires_at > utcnow()).count()
    if active >= 5:
        return jsonify(error="validation", message="Too many active links. Revoke some first."), 409
    token = secrets.token_urlsafe(32)
    t = ReportShareToken(report_id=r.id, token_hash=_h(token), expires_at=utcnow() + timedelta(hours=hours), created_by=g.user.id)
    db.session.add(t)
    audit("share_link_create", "review_report", r.id, {"hours": hours})
    db.session.commit()
    return jsonify(url=f"{current_app.config['FRONTEND_BASE_URL']}/shared/{token}", expires_at=t.expires_at.isoformat()), 201


@bp.get("/patient/reports/<int:rid>/share")
@roles_required("patient")
def list_share(rid):
    r = _own_report(rid)
    n = ReportShareToken.query.filter(ReportShareToken.report_id == r.id, ReportShareToken.revoked.is_(False),
                                      ReportShareToken.expires_at > utcnow()).all()
    return jsonify(active_links=[{"id": t.id, "expires_at": t.expires_at.isoformat()} for t in n])


@bp.delete("/patient/reports/<int:rid>/share")
@roles_required("patient")
def revoke_share(rid):
    r = _own_report(rid)
    n = ReportShareToken.query.filter_by(report_id=r.id, revoked=False).update({"revoked": True})
    audit("share_link_revoke", "review_report", r.id, {"count": n})
    db.session.commit()
    return jsonify(revoked=n)


# ---------- public: limited summary via share link ----------
def _rate_limited():
    limit, window = current_app.config["SHARE_RATE_LIMIT"]
    hits = current_app.extensions.setdefault("share_hits", {}).setdefault(request.remote_addr, deque())
    now = time.time()
    while hits and hits[0] < now - window:
        hits.popleft()
    hits.append(now)
    return len(hits) > limit


@bp.get("/shared/<token>")
def shared_report(token):
    if _rate_limited():
        return jsonify(error="rate_limited", message="Too many requests. Try again in a minute."), 429
    t = ReportShareToken.query.filter_by(token_hash=_h(token[:200])).first()
    if t is None or t.revoked or t.expires_at <= utcnow():
        audit("shared_report_denied", "review_report", t.report_id if t else None)
        db.session.commit()
        return jsonify(error="not_found", message="This link is invalid, expired or was revoked."), 404
    r = db.session.get(ReviewReport, t.report_id)
    s = r.snapshot_json
    audit("shared_report_view", "review_report", r.id)
    db.session.commit()
    # Deliberately limited: no email, no measurement history, no notes, no full plan text.
    return jsonify(summary={
        "patient_first_name": s["patient"]["name"].split()[0], "doctor_name": s["doctor"]["name"],
        "review_date": s["appointment"]["scheduled_at"], "risk_level": (s["prediction"] or {}).get("risk_level"),
        "probability": (s["prediction"] or {}).get("probability"),
        "plan_title": (s["diet_plan"] or {}).get("title"),
        "followup_instructions": s["appointment"]["followup_instructions"],
        "disclaimer": s["disclaimer"], "link_expires_at": t.expires_at.isoformat()})

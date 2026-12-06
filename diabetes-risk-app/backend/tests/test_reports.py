from datetime import datetime, timedelta
from extensions import db
from models import AuditLog, ReportShareToken, utcnow

FUTURE = (datetime.utcnow() + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")
FORM = dict(pregnancies=2, glucose=148, bmi=33.6, age=50)


def make_report(client, auth, app, summary="Doing well. Continue plan."):
    hd, hp = auth("d1@t"), auth("p1@t")
    pid = app.ids["p1"]
    client.post("/api/patient/predict", json=FORM, headers=hp)
    client.post(f"/api/doctor/patients/{pid}/diet-plans", headers=hd, json={"title": "Plan A", "meal_suggestions": "oats"})
    a = client.post(f"/api/doctor/patients/{pid}/appointments", headers=hd,
                    json={"scheduled_at": FUTURE, "reason": "3-month review", "followup_instructions": "Fasting test in 2 weeks"})
    aid = a.json["appointment"]["id"]
    r = client.post(f"/api/doctor/appointments/{aid}/report", headers=hd, json={"summary": summary})
    assert r.status_code == 201, r.json
    return r.json["report"], aid


def test_create_report_content_and_qr(client, auth, app):
    rep, aid = make_report(client, auth, app)
    assert rep["qr_png"].startswith("data:image/png;base64,")
    assert rep["public_id"] in rep["url"] and "/report/" in rep["url"]
    s = rep["snapshot"]
    assert s["prediction"]["risk_level"] in ("low", "moderate", "high")
    assert s["diet_plan"]["title"] == "Plan A" and s["appointment"]["followup_instructions"] == "Fasting test in 2 weeks"
    # QR must carry no patient data
    # The URL is only <base>/report/<random id>: no email, no patient id segment, nothing else.
    assert rep["url"].endswith("/report/" + rep["public_id"]) and "p1@t" not in rep["url"]
    assert len(rep["public_id"]) >= 20 and rep["public_id"] != str(app.ids["p1"])
    # reviewing marks the appointment completed
    appts = client.get("/api/patient/appointments", headers=auth("p1@t")).json["appointments"]
    assert appts[0]["status"] == "completed"


def test_duplicate_report_conflict(client, auth, app):
    rep, aid = make_report(client, auth, app)
    r = client.post(f"/api/doctor/appointments/{aid}/report", headers=auth("d1@t"), json={})
    assert r.status_code == 409 and r.json["report_id"] == rep["id"]


def test_owner_and_assigned_doctor_can_scan(client, auth, app):
    rep, _ = make_report(client, auth, app)
    for who in ("p1@t", "d1@t"):
        r = client.get(f"/api/reports/scan/{rep['public_id']}", headers=auth(who))
        assert r.status_code == 200 and r.json["report"]["id"] == rep["id"]


def test_others_cannot_scan_or_open(client, auth, app):
    rep, _ = make_report(client, auth, app)
    for who in ("p2@t", "d2@t"):
        h = auth(who)
        assert client.get(f"/api/reports/scan/{rep['public_id']}", headers=h).status_code == 404
        assert client.get(f"/api/reports/{rep['id']}", headers=h).status_code == 404
        assert client.get(f"/api/reports/{rep['id']}/pdf", headers=h).status_code == 404
    assert client.get(f"/api/reports/scan/{rep['public_id']}", headers=auth("admin@t")).status_code == 403
    assert client.get(f"/api/reports/scan/{rep['public_id']}").status_code == 401
    with app.app_context():
        assert AuditLog.query.filter_by(action="report_scan_denied").count() >= 2


def test_scan_is_audited(client, auth, app):
    rep, _ = make_report(client, auth, app)
    client.get(f"/api/reports/scan/{rep['public_id']}", headers=auth("p1@t"))
    with app.app_context():
        assert AuditLog.query.filter_by(action="report_scan").count() == 1


def test_pdf_for_owner(client, auth, app):
    rep, _ = make_report(client, auth, app)
    r = client.get(f"/api/reports/{rep['id']}/pdf", headers=auth("p1@t"))
    assert r.status_code == 200 and r.mimetype == "application/pdf" and r.data.startswith(b"%PDF")


def test_doctor_cannot_create_for_unassigned_or_other_doctors_appt(client, auth, app):
    hd1, hd2 = auth("d1@t"), auth("d2@t")
    a = client.post(f"/api/doctor/patients/{app.ids['p1']}/appointments", headers=hd1, json={"scheduled_at": FUTURE, "reason": "r"})
    aid = a.json["appointment"]["id"]
    assert client.post(f"/api/doctor/appointments/{aid}/report", headers=hd2, json={}).status_code == 404
    assert client.post(f"/api/doctor/appointments/{aid}/report", headers=auth("p1@t"), json={}).status_code == 403


def test_reassignment_moves_report_access(client, auth, app):
    rep, _ = make_report(client, auth, app)
    client.post("/api/admin/assignments", headers=auth("admin@t"), json={"patient_id": app.ids["p1"], "doctor_id": app.ids["d2"]})
    assert client.get(f"/api/reports/{rep['id']}", headers=auth("d1@t")).status_code == 404
    assert client.get(f"/api/reports/{rep['id']}", headers=auth("d2@t")).status_code == 200


def test_report_is_point_in_time_snapshot(client, auth, app):
    rep, _ = make_report(client, auth, app)
    hp = auth("p1@t")
    client.post("/api/patient/predict", json={"pregnancies": 0, "glucose": 70, "bmi": 20, "age": 25}, headers=hp)
    again = client.get(f"/api/reports/{rep['id']}", headers=hp).json["report"]
    assert again["snapshot"]["prediction"] == rep["snapshot"]["prediction"]


# ---------- share links ----------
def share(client, auth, rid, hours=24, who="p1@t"):
    return client.post(f"/api/patient/reports/{rid}/share", json={"hours": hours}, headers=auth(who))


def test_share_link_limited_content_and_hashed(client, auth, app):
    rep, _ = make_report(client, auth, app)
    r = share(client, auth, rep["id"])
    assert r.status_code == 201
    token = r.json["url"].rsplit("/", 1)[1]
    pub = client.get(f"/api/shared/{token}")        # NO login
    assert pub.status_code == 200
    body = pub.get_data(as_text=True)
    assert "email" not in body and "glucose" not in body and "meal_suggestions" not in body and "Fasting test" in body
    assert set(pub.json["summary"]) >= {"patient_first_name", "risk_level", "followup_instructions"}
    with app.app_context():
        assert all(token not in t.token_hash for t in ReportShareToken.query.all())   # only hash stored
        assert ReportShareToken.query.first().token_hash != token


def test_share_expired_revoked_invalid(client, auth, app):
    rep, _ = make_report(client, auth, app)
    t1 = share(client, auth, rep["id"]).json["url"].rsplit("/", 1)[1]
    t2 = share(client, auth, rep["id"]).json["url"].rsplit("/", 1)[1]
    with app.app_context():
        row = ReportShareToken.query.first(); row.expires_at = utcnow() - timedelta(minutes=1); db.session.commit()
    assert client.get(f"/api/shared/{t1}").status_code == 404           # expired
    assert client.get(f"/api/shared/{t2}").status_code == 200
    assert client.delete(f"/api/patient/reports/{rep['id']}/share", headers=auth("p1@t")).status_code == 200
    assert client.get(f"/api/shared/{t2}").status_code == 404           # revoked
    assert client.get("/api/shared/not-a-real-token").status_code == 404


def test_only_owner_can_share_and_hours_validated(client, auth, app):
    rep, _ = make_report(client, auth, app)
    assert share(client, auth, rep["id"], who="p2@t").status_code == 404
    assert share(client, auth, rep["id"], hours=500).status_code == 400
    assert client.post(f"/api/patient/reports/{rep['id']}/share", json={"hours": 5}, headers=auth("d1@t")).status_code == 403


def test_share_rate_limit(client, auth, app):
    app.config["SHARE_RATE_LIMIT"] = (5, 60)
    codes = [client.get("/api/shared/bogus").status_code for _ in range(7)]
    assert codes[:5] == [404] * 5 and 429 in codes[5:]

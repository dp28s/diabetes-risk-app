from datetime import datetime, timedelta
from conftest import PW

FORM = dict(pregnancies=2, glucose=148, blood_pressure=72, bmi=33.6, age=50, diabetes_pedigree=0.6)
FUTURE = (datetime.utcnow() + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")


# ---------- authentication ----------
def test_requires_token(client):
    assert client.get("/api/patient/predictions").status_code == 401
    assert client.get("/api/doctor/patients").status_code == 401
    assert client.get("/api/admin/users").status_code == 401


def test_pending_doctor_cannot_login(client):
    r = client.post("/api/auth/login", json={"email": "pending@t", "password": PW})
    assert r.status_code == 403


def test_wrong_password_and_lockout(client):
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": "p1@t", "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "p1@t", "password": PW}).status_code == 423


def test_cannot_self_register_as_admin(client):
    r = client.post("/api/auth/register", json={"email": "x@t.com", "full_name": "x", "password": "Abcdefg1", "role": "admin"})
    assert r.status_code == 400


def test_password_hashed(app):
    from models import User
    with app.app_context():
        assert PW not in User.query.first().password_hash


# ---------- role separation ----------
def test_patient_blocked_from_doctor_and_admin(client, auth):
    h = auth("p1@t")
    assert client.get("/api/doctor/patients", headers=h).status_code == 403
    assert client.get("/api/admin/users", headers=h).status_code == 403


def test_doctor_blocked_from_patient_and_admin(client, auth):
    h = auth("d1@t")
    assert client.get("/api/patient/predictions", headers=h).status_code == 403
    assert client.get("/api/admin/stats", headers=h).status_code == 403


def test_admin_has_no_clinical_endpoints(client, auth, app):
    h = auth("admin@t")
    assert client.get("/api/patient/predictions", headers=h).status_code == 403
    assert client.get(f"/api/doctor/patients/{app.ids['p1']}", headers=h).status_code == 403


# ---------- patient isolation ----------
def test_patient_sees_only_own_predictions(client, auth):
    h1, h2 = auth("p1@t"), auth("p2@t")
    assert client.post("/api/patient/predict", json=FORM, headers=h1).status_code == 201
    assert len(client.get("/api/patient/predictions", headers=h1).json["predictions"]) == 1
    assert client.get("/api/patient/predictions", headers=h2).json["predictions"] == []


def test_patient_cannot_modify_diet_plan(client, auth):
    h = auth("p1@t")
    assert client.post("/api/patient/diet-plans", json={}, headers=h).status_code == 405
    assert client.put("/api/patient/diet-plans/1", json={}, headers=h).status_code in (404, 405)


# ---------- doctor isolation (ID manipulation) ----------
def test_doctor_sees_only_assigned(client, auth, app):
    h = auth("d1@t")
    ids = [p["id"] for p in client.get("/api/doctor/patients", headers=h).json["patients"]]
    assert ids == [app.ids["p1"]]


def test_doctor_cannot_access_unassigned_by_id(client, auth, app):
    h = auth("d1@t")
    for key in ("p2", "p3"):
        pid = app.ids[key]
        assert client.get(f"/api/doctor/patients/{pid}", headers=h).status_code == 404
        assert client.post(f"/api/doctor/patients/{pid}/diet-plans", headers=h,
                           json={"title": "x", "meal_suggestions": "y"}).status_code == 404
        assert client.post(f"/api/doctor/patients/{pid}/notes", headers=h, json={"note": "x"}).status_code == 404
        assert client.post(f"/api/doctor/patients/{pid}/appointments", headers=h,
                           json={"scheduled_at": FUTURE, "reason": "r"}).status_code == 404
    assert client.get("/api/doctor/patients/999999", headers=h).status_code == 404


def test_doctor_cannot_edit_other_doctors_appointment(client, auth, app):
    h1, h2 = auth("d1@t"), auth("d2@t")
    a = client.post(f"/api/doctor/patients/{app.ids['p1']}/appointments", headers=h1,
                    json={"scheduled_at": FUTURE, "reason": "review"})
    assert a.status_code == 201
    aid = a.json["appointment"]["id"]
    assert client.put(f"/api/doctor/appointments/{aid}", headers=h2, json={"status": "cancelled"}).status_code == 404


def test_reassignment_moves_access(client, auth, app):
    ha, h1, h2 = auth("admin@t"), auth("d1@t"), auth("d2@t")
    pid = app.ids["p1"]
    assert client.get(f"/api/doctor/patients/{pid}", headers=h2).status_code == 404
    r = client.post("/api/admin/assignments", headers=ha, json={"patient_id": pid, "doctor_id": app.ids["d2"]})
    assert r.status_code == 201
    assert client.get(f"/api/doctor/patients/{pid}", headers=h2).status_code == 200
    assert client.get(f"/api/doctor/patients/{pid}", headers=h1).status_code == 404


# ---------- doctor workflow reaches patient ----------
def test_plan_appointment_note_visible_to_patient(client, auth, app):
    hd, hp = auth("d1@t"), auth("p1@t")
    pid = app.ids["p1"]
    plan = client.post(f"/api/doctor/patients/{pid}/diet-plans", headers=hd,
                       json={"title": "Plan A", "meal_suggestions": "oats"})
    assert plan.status_code == 201
    upd = client.put(f"/api/doctor/patients/{pid}/diet-plans/{plan.json['diet_plan']['id']}", headers=hd,
                     json={"meal_suggestions": "oats and dal"})
    assert upd.json["diet_plan"]["version"] == 2
    client.post(f"/api/doctor/patients/{pid}/appointments", headers=hd, json={"scheduled_at": FUTURE, "reason": "review"})
    client.post(f"/api/doctor/patients/{pid}/notes", headers=hd, json={"note": "private"})
    client.post(f"/api/doctor/patients/{pid}/notes", headers=hd, json={"note": "shared", "visible_to_patient": True})
    plans = client.get("/api/patient/diet-plans", headers=hp).json["diet_plans"]
    assert {p["status"] for p in plans} == {"active", "archived"}
    assert len(client.get("/api/patient/appointments", headers=hp).json["appointments"]) == 1
    assert [n["note"] for n in client.get("/api/patient/notes", headers=hp).json["notes"]] == ["shared"]


# ---------- ML integration ----------
def test_prediction_is_real_model_output(client, auth):
    h = auth("p1@t")
    hi = client.post("/api/patient/predict", headers=h, json={**FORM, "glucose": 190, "bmi": 40}).json
    lo = client.post("/api/patient/predict", headers=h, json={"pregnancies": 0, "glucose": 80, "bmi": 21, "age": 24}).json
    assert hi["prediction"]["probability"] > lo["prediction"]["probability"]
    assert "not a medical diagnosis" in hi["disclaimer"]


def test_predict_validation(client, auth):
    h = auth("p1@t")
    r = client.post("/api/patient/predict", headers=h, json={"glucose": 9999, "bmi": "abc", "age": 30})
    assert r.status_code == 400 and "glucose" in r.json["fields"] and "bmi" in r.json["fields"]


def test_sql_injection_string_is_harmless(client):
    r = client.post("/api/auth/login", json={"email": "' OR 1=1 --", "password": "x"})
    assert r.status_code == 401


# ---------- admin ----------
def test_admin_suspend_blocks_existing_token(client, auth, app):
    hp, ha = auth("p3@t"), auth("admin@t")
    assert client.put(f"/api/admin/users/{app.ids['p3']}/status", headers=ha, json={"status": "suspended"}).status_code == 200
    assert client.get("/api/patient/profile", headers=hp).status_code == 403


def test_admin_stats_and_audit(client, auth):
    ha = auth("admin@t")
    assert client.get("/api/admin/stats", headers=ha).json["total_patients"] == 3
    assert any(l["action"] == "login" for l in client.get("/api/admin/audit-logs", headers=ha).json["logs"])
    assert client.get("/api/admin/system-status", headers=ha).json["model"] == "loaded"


# ---------- language preference ----------
def test_language_preference_saved_and_validated(client, auth):
    h = auth("p1@t")
    assert client.put("/api/auth/me", json={"preferred_language": "kn"}, headers=h).json["user"]["preferred_language"] == "kn"
    assert client.get("/api/auth/me", headers=h).json["user"]["preferred_language"] == "kn"
    assert client.put("/api/auth/me", json={"preferred_language": "xx"}, headers=h).status_code == 400

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from sqlalchemy.pool import StaticPool
from werkzeug.security import generate_password_hash
from app import create_app
from extensions import db
from models import User, PatientProfile, DoctorProfile, Assignment

PW = "Test@12345"


@pytest.fixture()
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://",
                      "SQLALCHEMY_ENGINE_OPTIONS": {"poolclass": StaticPool,
                                                    "connect_args": {"check_same_thread": False}}})
    with app.app_context():
        db.drop_all(); db.create_all()
        import ml_service; ml_service.init_model(app)
        def mk(email, role, status="active"):
            u = User(email=email, full_name=email, role=role, status=status, password_hash=generate_password_hash(PW))
            db.session.add(u); db.session.flush()
            db.session.add(PatientProfile(user_id=u.id) if role == "patient" else
                           DoctorProfile(user_id=u.id) if role == "doctor" else PatientProfile(user_id=u.id + 10**6)) \
                if role != "admin" else None
            return u
        admin = mk("admin@t", "admin"); d1 = mk("d1@t", "doctor"); d2 = mk("d2@t", "doctor")
        p1 = mk("p1@t", "patient"); p2 = mk("p2@t", "patient"); p3 = mk("p3@t", "patient")
        mk("pending@t", "doctor", "pending")
        db.session.add(Assignment(patient_id=p1.id, doctor_id=d1.id, assigned_by=admin.id))
        db.session.add(Assignment(patient_id=p2.id, doctor_id=d2.id, assigned_by=admin.id))
        db.session.commit()
        app.ids = dict(admin=admin.id, d1=d1.id, d2=d2.id, p1=p1.id, p2=p2.id, p3=p3.id)
    yield app


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth(client):
    def _login(email):
        r = client.post("/api/auth/login", json={"email": email, "password": PW})
        assert r.status_code == 200, r.json
        return {"Authorization": "Bearer " + r.json["access_token"]}
    return _login

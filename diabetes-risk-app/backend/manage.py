"""Usage (from project root):
   python backend/manage.py init-db
   python backend/manage.py create-admin
   python backend/manage.py seed-demo      # clearly-labelled SAMPLE accounts
"""
import getpass, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from werkzeug.security import generate_password_hash
from app import create_app
from extensions import db
from datetime import timedelta
from models import User, PatientProfile, DoctorProfile, Assignment, Appointment, utcnow


def add_user(email, name, role, pw, status="active"):
    u = User(email=email, full_name=name, role=role, status=status, password_hash=generate_password_hash(pw))
    db.session.add(u); db.session.flush()
    if role == "patient": db.session.add(PatientProfile(user_id=u.id))
    if role == "doctor": db.session.add(DoctorProfile(user_id=u.id, specialization="General Medicine (sample)"))
    return u


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    app = create_app()
    with app.app_context():
        if cmd == "init-db":
            db.create_all(); print("Tables created.")
        elif cmd == "create-admin":
            email = input("Admin email: ").strip().lower()
            pw = getpass.getpass("Password (min 8, letters+digits): ")
            add_user(email, "Administrator", "admin", pw); db.session.commit(); print("Admin created.")
        elif cmd == "seed-demo":
            pw = "Demo@12345"
            adm = add_user("admin@demo.local", "Demo Admin (sample)", "admin", pw)
            d1 = add_user("doctor1@demo.local", "Dr. Sample One (demo)", "doctor", pw)
            d2 = add_user("doctor2@demo.local", "Dr. Sample Two (demo)", "doctor", pw)
            ps = [add_user(f"patient{i}@demo.local", f"Sample Patient {i} (demo)", "patient", pw) for i in (1, 2, 3)]
            db.session.flush()
            db.session.add(Assignment(patient_id=ps[0].id, doctor_id=d1.id, assigned_by=adm.id))
            db.session.add(Assignment(patient_id=ps[1].id, doctor_id=d2.id, assigned_by=adm.id))
            # one SAMPLE completed review with a report, so the Reports screens are not empty
            from routes.reports import create_report
            ap = Appointment(patient_id=ps[0].id, doctor_id=d1.id, scheduled_at=utcnow() - timedelta(days=2), status="completed",
                             reason="Sample 3-month review (demo)", followup_instructions="Sample: repeat fasting glucose test in 2 weeks.")
            db.session.add(ap); db.session.flush()
            create_report(ap, "Sample review summary (demo data, not a real patient).")
            db.session.commit()
            print("SAMPLE accounts created (not real people). Password for all:", pw)
            print("admin@demo.local, doctor1/2@demo.local, patient1/2/3@demo.local (patient3 is unassigned)")
        else:
            print(__doc__)


if __name__ == "__main__":
    main()

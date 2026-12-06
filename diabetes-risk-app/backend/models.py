from datetime import datetime, date
from extensions import db


def utcnow():
    from datetime import timezone
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(db.Model):
    __abstract__ = True
    _hidden = ()

    def to_dict(self):
        out = {}
        for c in self.__table__.columns:
            if c.name in self._hidden:
                continue
            v = getattr(self, c.name)
            out[c.name] = v.isoformat() if isinstance(v, (datetime, date)) else (float(v) if hasattr(v, "as_tuple") else v)
        return out


class User(Base):
    __tablename__ = "users"
    _hidden = ("password_hash", "failed_logins")
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(10), nullable=False)
    status = db.Column(db.String(12), nullable=False, default="pending")
    preferred_language = db.Column(db.String(5), nullable=False, default="en")
    failed_logins = db.Column(db.Integer, nullable=False, default=0)
    last_login_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class PatientProfile(Base):
    __tablename__ = "patient_profiles"
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    date_of_birth = db.Column(db.Date)
    sex = db.Column(db.String(10))
    phone = db.Column(db.String(20))
    height_cm = db.Column(db.Numeric(5, 1))
    family_history_diabetes = db.Column(db.Boolean, nullable=False, default=False)
    medical_history = db.Column(db.Text)
    medications = db.Column(db.Text)
    food_preferences = db.Column(db.Text)


class DoctorProfile(Base):
    __tablename__ = "doctor_profiles"
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    specialization = db.Column(db.String(100))
    license_number = db.Column(db.String(50))
    phone = db.Column(db.String(20))


class Assignment(Base):
    __tablename__ = "assignments"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    assigned_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    assigned_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    ended_at = db.Column(db.DateTime)


class HealthMeasurement(Base):
    __tablename__ = "health_measurements"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    pregnancies = db.Column(db.Integer)
    glucose = db.Column(db.Numeric(5, 1))
    blood_pressure = db.Column(db.Numeric(5, 1))
    skin_thickness = db.Column(db.Numeric(4, 1))
    insulin = db.Column(db.Numeric(6, 1))
    bmi = db.Column(db.Numeric(4, 1))
    diabetes_pedigree = db.Column(db.Numeric(4, 3))
    age = db.Column(db.Integer)
    weight_kg = db.Column(db.Numeric(5, 1))
    recorded_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class FoodActivityLog(Base):
    __tablename__ = "food_activity_logs"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    log_date = db.Column(db.Date, nullable=False)
    meal_details = db.Column(db.Text)
    walking_steps = db.Column(db.Integer)
    exercise_minutes = db.Column(db.Integer)
    sleep_hours = db.Column(db.Numeric(3, 1))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class ModelVersion(Base):
    __tablename__ = "model_versions"
    id = db.Column(db.Integer, primary_key=True)
    version_label = db.Column(db.String(50), unique=True, nullable=False)
    algorithm = db.Column(db.String(50), nullable=False)
    file_path = db.Column(db.String(255), nullable=False)
    metrics_json = db.Column(db.JSON)
    is_active = db.Column(db.Boolean, nullable=False, default=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Prediction(Base):
    __tablename__ = "predictions"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    measurement_id = db.Column(db.Integer, db.ForeignKey("health_measurements.id"), nullable=False)
    model_version_id = db.Column(db.Integer, db.ForeignKey("model_versions.id"), nullable=False)
    probability = db.Column(db.Numeric(5, 4), nullable=False)
    risk_level = db.Column(db.String(10), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class DietPlan(Base):
    __tablename__ = "diet_plans"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    meal_suggestions = db.Column(db.Text, nullable=False)
    precautions = db.Column(db.Text)
    lifestyle_recommendations = db.Column(db.Text)
    version = db.Column(db.Integer, nullable=False, default=1)
    status = db.Column(db.String(10), nullable=False, default="active")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class Appointment(Base):
    __tablename__ = "appointments"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    scheduled_at = db.Column(db.DateTime, nullable=False)
    reason = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(10), nullable=False, default="upcoming")
    followup_instructions = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class FollowupNote(Base):
    __tablename__ = "followup_notes"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    appointment_id = db.Column(db.Integer, db.ForeignKey("appointments.id"))
    note_type = db.Column(db.String(15), nullable=False, default="observation")
    note = db.Column(db.Text, nullable=False)
    visible_to_patient = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = db.Column(db.BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True)
    actor_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    action = db.Column(db.String(80), nullable=False)
    entity_type = db.Column(db.String(50))
    entity_id = db.Column(db.Integer)
    ip_address = db.Column(db.String(45))
    details = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class ReviewReport(Base):
    """Point-in-time snapshot of a completed review. public_id is an unguessable identifier
    (NOT a credential): opening a report still requires login as the patient or their assigned doctor."""
    __tablename__ = "review_reports"
    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey("appointments.id"), nullable=False, unique=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    public_id = db.Column(db.String(32), unique=True, nullable=False)
    snapshot_json = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class ReportShareToken(Base):
    """Temporary public link. Only the SHA-256 of the token is stored."""
    __tablename__ = "report_share_tokens"
    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("review_reports.id", ondelete="CASCADE"), nullable=False)
    token_hash = db.Column(db.String(64), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    revoked = db.Column(db.Boolean, nullable=False, default=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

import os
from datetime import timedelta
from urllib.parse import quote_plus
from dotenv import load_dotenv

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(ROOT, ".env"))


def _db_uri():
    if os.getenv("USE_SQLITE", "false").lower() == "true":
        return "sqlite:///" + os.path.join(ROOT, "diabetes_demo.db")
    return "mysql+pymysql://{u}:{p}@{h}:{port}/{n}?charset=utf8mb4".format(
        u=quote_plus(os.getenv("DB_USER", "root")), p=quote_plus(os.getenv("DB_PASSWORD", "")),
        h=os.getenv("DB_HOST", "localhost"), port=os.getenv("DB_PORT", "3306"),
        n=os.getenv("DB_NAME", "diabetes_risk"))


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY") or "dev-only-change-me"
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or "dev-only-jwt-change-me"
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=2)
    SQLALCHEMY_DATABASE_URI = _db_uri()
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    MODEL_PATH = os.path.join(ROOT, os.getenv("MODEL_PATH", "ml/models/diabetes_pipeline.joblib"))
    METRICS_PATH = os.path.join(ROOT, "ml", "models", "metrics.json")
    ML_DIR = os.path.join(ROOT, "ml")
    FRONTEND_BASE_URL = os.getenv("FRONTEND_BASE_URL", "http://localhost:5173").rstrip("/")
    SHARE_RATE_LIMIT = (30, 60)   # requests, seconds (per IP) for public share links
    MAX_FAILED_LOGINS = 5
    MAX_CONTENT_LENGTH = 1024 * 1024

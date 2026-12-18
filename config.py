"""Application configuration loaded from environment variables (.env)."""
import os
import secrets
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


def _bool(name, default=False):
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


class Config:
    # A missing SECRET_KEY falls back to a random per-process key (sessions reset on restart).
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
    SECRET_KEY_FROM_ENV = bool(os.getenv("SECRET_KEY"))

    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "esa_app")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "exam_seat_allocation")
    DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "5"))

    # Session cookie hardening
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE", False)  # True behind HTTPS
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)

    WTF_CSRF_TIME_LIMIT = None  # token valid for the whole session
    ALLOCATION_LOCK_TIMEOUT = int(os.getenv("ALLOCATION_LOCK_TIMEOUT", "10"))

    COLLEGE_NAME = os.getenv("COLLEGE_NAME", "Demo Institute of Technology")
    DEBUG = _bool("FLASK_DEBUG", False)

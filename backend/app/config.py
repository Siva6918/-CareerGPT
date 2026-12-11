"""Application configuration loaded from backend/.env."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv


def load_env() -> None:
    env_path = Path(__file__).resolve().parents[1] / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)


def _is_placeholder(val: str) -> bool:
    if not val:
        return True
    low = val.strip().lower()
    markers = ("change-me", "placeholder", "<user>", "<password>", "<cluster>", "your_", "your-", "xxx")
    return any(m in low for m in markers)


def validate_production_env() -> None:
    """Refuse to start in production if required secrets are missing or placeholders.

    Prints only variable names, never values.
    """
    required = [
        ("FRONTEND_ORIGIN", os.getenv("FRONTEND_ORIGIN", "") or os.getenv("CORS_ORIGIN", "")),
        ("MONGODB_URI", os.getenv("MONGODB_URI", "")),
        ("JWT_SECRET_KEY", os.getenv("JWT_SECRET_KEY", "") or os.getenv("JWT_SECRET", "")),
        ("PILOT_HMAC_SECRET", os.getenv("PILOT_HMAC_SECRET", "")),
        ("GEMINI_API_KEY", os.getenv("GEMINI_API_KEY", "")),
    ]
    missing = [name for name, val in required if _is_placeholder(val.strip())]
    if missing:
        msg = "Refusing to start in production: missing or placeholder env vars: " + ", ".join(missing)
        print(msg, flush=True)
        raise RuntimeError(msg)


class Config:
    def __init__(self) -> None:
        load_env()
        app_env = (os.getenv("APP_ENV") or os.getenv("FLASK_ENV") or "development").strip().lower()
        self.APP_ENV = app_env
        self.FLASK_ENV = app_env
        self.IS_PRODUCTION = app_env == "production"
        self.PORT = int(os.getenv("PORT", "5000"))

        frontend_origin = (os.getenv("FRONTEND_ORIGIN") or os.getenv("CORS_ORIGIN") or "http://localhost:5173").strip()
        self.FRONTEND_ORIGIN = frontend_origin
        self.CORS_ORIGIN = frontend_origin

        self.MONGODB_URI = os.getenv("MONGODB_URI", "").strip()
        self.MONGODB_DB = os.getenv("MONGODB_DB", "").strip()
        self.JWT_SECRET_KEY = (os.getenv("JWT_SECRET_KEY") or os.getenv("JWT_SECRET") or "dev-insecure-change-me").strip()
        self.JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=1)

        max_mb = int(os.getenv("MAX_UPLOAD_MB", "5"))
        self.MAX_UPLOAD_MB = max_mb
        # Allow up to 12 MB request bodies for 10 MB WAV audio uploads while resume parser enforces MAX_UPLOAD_MB.
        self.MAX_CONTENT_LENGTH = max(max_mb, 12) * 1024 * 1024
        self.MODELS_DIR = os.getenv("MODELS_DIR", "../resources/models")
        self.TESTING = False

        if self.IS_PRODUCTION:
            self.SESSION_COOKIE_SECURE = True
            self.SESSION_COOKIE_HTTPONLY = True
            self.SESSION_COOKIE_SAMESITE = "Lax"
            self.JWT_COOKIE_SECURE = True
            self.PREFERRED_URL_SCHEME = "https"

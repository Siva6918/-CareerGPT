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


class Config:
    def __init__(self) -> None:
        load_env()
        self.FLASK_ENV = os.getenv("FLASK_ENV", "development")
        self.PORT = int(os.getenv("PORT", "5000"))
        self.CORS_ORIGIN = os.getenv("CORS_ORIGIN", "http://localhost:5173")
        self.MONGODB_URI = os.getenv("MONGODB_URI", "").strip()
        self.MONGODB_DB = os.getenv("MONGODB_DB", "").strip()
        self.JWT_SECRET_KEY = os.getenv("JWT_SECRET", "dev-insecure-change-me")
        self.JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=1)
        max_mb = int(os.getenv("MAX_UPLOAD_MB", "5"))
        self.MAX_UPLOAD_MB = max_mb
        self.MAX_CONTENT_LENGTH = max_mb * 1024 * 1024
        self.MODELS_DIR = os.getenv("MODELS_DIR", "../resources/models")
        self.TESTING = False

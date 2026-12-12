"""Flask extensions and MongoDB database handle."""

from __future__ import annotations

from typing import Any

import certifi
from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_socketio import SocketIO
from pymongo import ASCENDING, MongoClient

from .errors import api_error

jwt = JWTManager()
cors = CORS()
socketio = SocketIO()

_mongo_client: MongoClient | None = None
_db: Any = None


def init_db(app: Flask) -> None:
    """Initialize MongoDB connection and required indexes."""
    global _mongo_client, _db

    if app.config.get("TEST_DB") is not None:
        _db = app.config["TEST_DB"]
        return

    uri = app.config.get("MONGODB_URI", "")
    if not uri:
        _db = None
        return

    _mongo_client = MongoClient(
        uri,
        tlsCAFile=certifi.where(),
        serverSelectionTimeoutMS=5000,
    )
    db_override = (app.config.get("MONGODB_DB") or "").strip()
    db = _mongo_client[db_override] if db_override else _mongo_client.get_default_database()
    if db is None:
        db = _mongo_client["careergpt"]
    _db = db

    try:
        _db["users"].create_index([("email", ASCENDING)], unique=True)
        _db["profiles"].create_index([("user_id", ASCENDING)], unique=True)
        _db["portfolios"].create_index([("user_id", ASCENDING)], unique=True)
        _db["portfolios"].create_index([("username", ASCENDING)], unique=True, sparse=True)
        _db["onet_roles"].create_index([("soc_code", ASCENDING)], unique=True)
        _db["resumes"].create_index([("owner_id", ASCENDING), ("sha256", ASCENDING)])
        _db["resume_analyses"].create_index([("owner_id", ASCENDING), ("analysis_id", ASCENDING)])
        _db["saved_jobs"].create_index([("user_id", ASCENDING), ("job_id", ASCENDING)], unique=True)
        _db["assistant_chats"].create_index([("user_id", ASCENDING)], unique=True)
    except Exception:
        # Keep app bootable even if DB is temporarily unreachable; /api/health reports status.
        pass


def get_db() -> Any:
    """Return active database handle (real MongoDB or test double)."""
    return _db


def check_db_health() -> str:
    """Return 'up' if database responds to ping, else 'down'."""
    if _db is None:
        return "down"
    try:
        if hasattr(_db, "command"):
            _db.command("ping")
            return "up"
        if _mongo_client is not None:
            _mongo_client.admin.command("ping")
            return "up"
        return "up"
    except Exception:
        return "down"


def configure_jwt_callbacks() -> None:
    @jwt.unauthorized_loader
    def _missing_token(reason: str):
        return api_error("UNAUTHORIZED", reason or "Missing authorization token.", status=401)

    @jwt.invalid_token_loader
    def _invalid_token(reason: str):
        return api_error("UNAUTHORIZED", reason or "Invalid authorization token.", status=401)

    @jwt.expired_token_loader
    def _expired_token(_jwt_header, _jwt_payload):
        return api_error("UNAUTHORIZED", "Session expired. Please log in again.", status=401)

"""Authentication service."""

from __future__ import annotations

import uuid
from typing import Any

import bcrypt
from flask_jwt_extended import create_access_token
from pymongo.errors import DuplicateKeyError

from app.extensions import get_db


def _public_user(user_doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user_doc["id"],
        "name": user_doc["name"],
        "email": user_doc["email"],
        "roll_no": user_doc.get("roll_no"),
    }


def register_user(name: str, email: str, password: str, roll_no: str | None = None) -> dict[str, Any]:
    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")

    email_norm = email.strip().lower()
    if db["users"].find_one({"email": email_norm}):
        raise ValueError("EMAIL_EXISTS")

    pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    user_doc = {
        "id": str(uuid.uuid4()),
        "name": name.strip(),
        "email": email_norm,
        "password_hash": pw_hash,
        "roll_no": roll_no.strip() if roll_no else None,
    }
    try:
        db["users"].insert_one(user_doc)
    except DuplicateKeyError as exc:
        raise ValueError("EMAIL_EXISTS") from exc

    token = create_access_token(identity=user_doc["id"])
    return {"token": token, "user": _public_user(user_doc)}


def login_user(email: str, password: str) -> dict[str, Any] | None:
    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")

    email_norm = email.strip().lower()
    user_doc = db["users"].find_one({"email": email_norm})
    if not user_doc:
        return None

    stored_hash = user_doc.get("password_hash", "").encode("utf-8")
    if not bcrypt.checkpw(password.encode("utf-8"), stored_hash):
        return None

    token = create_access_token(identity=user_doc["id"])
    return {"token": token, "user": _public_user(user_doc)}


def get_me(user_id: str) -> dict[str, Any] | None:
    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")

    user_doc = db["users"].find_one({"id": user_id})
    if not user_doc:
        return None

    profile_doc = db["profiles"].find_one({"user_id": user_id}, {"_id": 0, "user_id": 0})
    onboarding_done = bool(profile_doc and profile_doc.get("consent_camera_mic"))
    return {
        "user": _public_user(user_doc),
        "profile": profile_doc,
        "onboarding_done": onboarding_done,
    }

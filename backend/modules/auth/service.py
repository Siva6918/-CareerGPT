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


def _delete_many(col: Any, query: dict[str, Any]) -> int:
    if hasattr(col, "delete_many"):
        res = col.delete_many(query)
        return int(getattr(res, "deleted_count", 0))
    cnt = 0
    while col.find_one(query):
        col.delete_one(query)
        cnt += 1
    return cnt


def delete_my_account(user_id: str) -> dict[str, int]:
    """Delete the user and all associated data across every collection and GridFS."""
    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")

    deleted: dict[str, int] = {}

    # GridFS resume_files cleanup
    try:
        import gridfs

        if hasattr(db, "command"):
            fs = gridfs.GridFSBucket(db, bucket_name="resume_files")
            for fdoc in list(db["resume_files.files"].find({"metadata.owner_id": user_id}, {"_id": 1})):
                fs.delete(fdoc["_id"])
    except Exception:
        pass
    deleted["resume_files"] = _delete_many(db["resume_files.files"], {"metadata.owner_id": user_id})

    for col_name, key in (
        ("resumes", "owner_id"),
        ("resume_analyses", "owner_id"),
        ("interview_sessions", "owner_id"),
        ("interview_reports", "owner_id"),
        ("skillgap_analyses", "user_id"),
        ("roadmaps", "owner_id"),
        ("saved_jobs", "user_id"),
        ("crs_history", "user_id"),
        ("mentor_log", "user_id"),
        ("coding_stats", "user_id"),
        ("portfolios", "user_id"),
        ("profiles", "user_id"),
    ):
        deleted[col_name] = _delete_many(db[col_name], {key: user_id})

    try:
        from modules.crs.service import compute_pseudo_id

        deleted["crs_training_rows"] = _delete_many(db["crs_training_rows"], {"pseudo_id": compute_pseudo_id(user_id)})
    except Exception:
        deleted["crs_training_rows"] = 0

    deleted["users"] = _delete_many(db["users"], {"id": user_id})
    return deleted

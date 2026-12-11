"""Profile & Living Portfolio routes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flask import Blueprint, current_app, jsonify, request, send_from_directory
from flask_jwt_extended import get_jwt_identity, jwt_required
from pydantic import BaseModel, Field

from app.errors import api_error
from app.extensions import get_db
from modules.profile.service import (
    connect_coding_platform,
    get_coding_stats,
    get_full_portfolio,
    get_public_portfolio,
    save_uploaded_file,
    seed_sample_portfolio,
    sync_coding_platform,
    update_section,
    update_visibility,
)

profile_bp = Blueprint("profile", __name__)


class ProfileSchema(BaseModel):
    cgpa: float = Field(ge=0.0, le=10.0)
    branch: str = Field(min_length=1, max_length=80)
    backlogs: int = Field(ge=0, le=50)
    internships: int = Field(ge=0, le=20)
    target_role_soc: str = Field(min_length=1, max_length=30)
    target_role_title: str = Field(min_length=1, max_length=150)
    consent_camera_mic: bool


class CodingConnectSchema(BaseModel):
    platform: str = Field(min_length=2, max_length=30)
    username: str = Field(min_length=1, max_length=80)


class CodingSyncSchema(BaseModel):
    platform: str = Field(min_length=2, max_length=30)


class VisibilitySchema(BaseModel):
    username: str | None = Field(default=None, max_length=30)
    is_public: bool = False
    public_sections: dict[str, bool] = Field(default_factory=dict)


def upsert_profile(user_id: str, data: dict[str, Any]) -> dict[str, Any]:
    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")

    doc = {"user_id": user_id, **data}
    db["profiles"].update_one({"user_id": user_id}, {"$set": doc}, upsert=True)
    clean_profile = {k: v for k, v in doc.items() if k != "user_id"}
    return {
        "profile": clean_profile,
        "onboarding_done": bool(clean_profile.get("consent_camera_mic")),
    }


@profile_bp.put("/profile")
@jwt_required()
def update_profile():
    user_id = get_jwt_identity()
    payload = ProfileSchema.model_validate(request.get_json(silent=True) or {})
    res = upsert_profile(user_id, payload.model_dump())
    try:
        from modules.crs.service import recompute_and_store

        recompute_and_store(user_id, get_db())
    except Exception:
        pass
    try:
        from modules.mentor.service import on_event

        on_event(user_id, "profile", get_db())
    except Exception:
        pass
    return jsonify(res), 200


@profile_bp.delete("/me")
@jwt_required()
def delete_me():
    from modules.auth.service import delete_my_account

    user_id = get_jwt_identity()
    deleted = delete_my_account(user_id)
    return jsonify({"deleted": True, "counts": deleted}), 200


@profile_bp.get("/profile/full")
@jwt_required()
def get_portfolio():
    user_id = get_jwt_identity()
    data = get_full_portfolio(user_id)
    if not data:
        return api_error("NOT_FOUND", "Profile not found.", status=404)
    return jsonify(data), 200


@profile_bp.put("/profile/sections/<section>")
@jwt_required()
def put_section(section: str):
    user_id = get_jwt_identity()
    body = request.get_json(silent=True)
    if body is None:
        return api_error("VALIDATION_ERROR", "JSON body is required.", status=400)
    try:
        updated = update_section(user_id, section, body.get("data", body))
    except ValueError as exc:
        return api_error("VALIDATION_ERROR", str(exc), status=400)
    if section in {"education", "coding"}:
        try:
            from modules.crs.service import recompute_and_store

            recompute_and_store(user_id, get_db())
        except Exception:
            pass
    return jsonify(updated), 200


@profile_bp.post("/profile/upload")
@jwt_required()
def upload_asset():
    user_id = get_jwt_identity()
    file = request.files.get("file")
    kind = (request.form.get("kind") or "certificate").strip().lower()
    if file is None or not file.filename:
        return api_error("VALIDATION_ERROR", "File is required.", status=400, fields={"file": "required"})
    try:
        url = save_uploaded_file(user_id, file, kind)
    except ValueError as exc:
        return api_error("VALIDATION_ERROR", str(exc), status=400, fields={"file": str(exc)})
    return jsonify({"url": url}), 201


@profile_bp.get("/profile/uploads/<user_id>/<filename>")
def serve_upload(user_id: str, filename: str):
    uploads_dir = Path(__file__).resolve().parents[2] / "uploads" / user_id
    return send_from_directory(uploads_dir, filename)


@profile_bp.get("/profile/coding")
@jwt_required()
def list_coding():
    user_id = get_jwt_identity()
    return jsonify(get_coding_stats(user_id)), 200


@profile_bp.post("/profile/coding/connect")
@jwt_required()
def connect_coding():
    user_id = get_jwt_identity()
    payload = CodingConnectSchema.model_validate(request.get_json(silent=True) or {})
    try:
        res = connect_coding_platform(user_id, payload.platform, payload.username)
    except ValueError as exc:
        return api_error("VALIDATION_ERROR", str(exc), status=400)
    except RuntimeError as exc:
        return api_error("UPSTREAM_ERROR", str(exc), status=502)
    return jsonify(res), 200


@profile_bp.post("/profile/coding/sync")
@jwt_required()
def sync_coding():
    user_id = get_jwt_identity()
    payload = CodingSyncSchema.model_validate(request.get_json(silent=True) or {})
    try:
        res = sync_coding_platform(user_id, payload.platform, force=True)
    except ValueError as exc:
        return api_error("VALIDATION_ERROR", str(exc), status=400)
    except RuntimeError as exc:
        return api_error("UPSTREAM_ERROR", str(exc), status=502)
    return jsonify(res), 200


@profile_bp.put("/profile/visibility")
@jwt_required()
def put_visibility():
    user_id = get_jwt_identity()
    payload = VisibilitySchema.model_validate(request.get_json(silent=True) or {})
    try:
        updated = update_visibility(
            user_id,
            payload.username,
            payload.is_public,
            payload.public_sections,
        )
    except ValueError as exc:
        code = str(exc)
        if code == "USERNAME_INVALID":
            return api_error(
                "VALIDATION_ERROR",
                "Username must be 3-20 lowercase letters, numbers, hyphens, or underscores.",
                status=400,
                fields={"username": "must match [a-z0-9_-]{3,20}"},
            )
        if code == "USERNAME_TAKEN":
            return api_error(
                "CONFLICT",
                "That username is already taken.",
                status=409,
                fields={"username": "already taken"},
            )
        raise
    return jsonify(updated), 200


@profile_bp.get("/public/<username>")
def get_public_profile(username: str):
    data = get_public_portfolio(username)
    if not data:
        return api_error("NOT_FOUND", "Public profile not found or private.", status=404)
    return jsonify(data), 200


@profile_bp.post("/dev/seed-profile")
@jwt_required()
def seed_profile():
    if current_app.config.get("FLASK_ENV") != "development":
        return api_error("FORBIDDEN", "Seed endpoint is only available in development.", status=403)
    user_id = get_jwt_identity()
    return jsonify(seed_sample_portfolio(user_id)), 200

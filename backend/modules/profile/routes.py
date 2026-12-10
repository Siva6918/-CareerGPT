"""Profile service and routes."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from pydantic import BaseModel, Field

from app.extensions import get_db

profile_bp = Blueprint("profile", __name__)


class ProfileSchema(BaseModel):
    cgpa: float = Field(ge=0.0, le=10.0)
    branch: str = Field(min_length=1, max_length=80)
    backlogs: int = Field(ge=0, le=50)
    internships: int = Field(ge=0, le=20)
    target_role_soc: str = Field(min_length=1, max_length=30)
    target_role_title: str = Field(min_length=1, max_length=150)
    consent_camera_mic: bool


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
    result = upsert_profile(user_id, payload.model_dump())
    return jsonify(result), 200

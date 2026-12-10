"""Skill Gap & Roadmap routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from pydantic import BaseModel, Field

from modules.skillgap.service import analyze_skillgap_mock

skillgap_bp = Blueprint("skillgap", __name__)


class SkillGapSchema(BaseModel):
    resume_id: str = Field(min_length=1, max_length=120)
    target_role_soc: str = Field(min_length=1, max_length=30)
    weeks: int = Field(default=4, ge=1, le=12)


@skillgap_bp.post("/analyze")
@jwt_required()
def analyze_skillgap():
    payload = SkillGapSchema.model_validate(request.get_json(silent=True) or {})
    return jsonify(analyze_skillgap_mock(payload.resume_id, payload.target_role_soc, payload.weeks)), 200

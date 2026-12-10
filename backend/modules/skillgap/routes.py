"""Skill Gap & Roadmap routes (Module 3)."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from pydantic import BaseModel, Field

from app.errors import api_error
from app.extensions import get_db
from modules.skillgap.service import (
    SkillGapError,
    analyze_skillgap,
    get_latest_skillgap,
    mark_skill_learned,
    regenerate_roadmap,
    toggle_roadmap_task,
)

skillgap_bp = Blueprint("skillgap", __name__)

RATE_LIMIT_PER_MIN = 20
_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def _check_rate_limit(user_id: str) -> bool:
    now = time.monotonic()
    with _RATE_LOCK:
        q = _RATE_BUCKETS[user_id]
        while q and now - q[0] > 60.0:
            q.popleft()
        if len(q) >= RATE_LIMIT_PER_MIN:
            return False
        q.append(now)
        return True


class SkillGapAnalyzeSchema(BaseModel):
    resume_id: str | None = Field(default=None, max_length=120)
    target: str | None = Field(default=None, max_length=120)
    target_role_soc: str | None = Field(default=None, max_length=120)
    weeks: int = Field(default=4, ge=2, le=8)
    hours_per_week: int = Field(default=10, ge=3, le=30)
    self_ratings: dict[str, int] | None = None
    ecosystem: str | None = Field(default=None, max_length=20)


class TaskToggleSchema(BaseModel):
    done: bool


class LearnedSkillSchema(BaseModel):
    skill: str = Field(min_length=1, max_length=80)


class RegenerateSchema(BaseModel):
    weeks: int | None = Field(default=None, ge=2, le=8)
    hours_per_week: int | None = Field(default=None, ge=3, le=30)


@skillgap_bp.post("/analyze")
@jwt_required()
def post_analyze():
    user_id = get_jwt_identity()
    if not _check_rate_limit(user_id):
        return api_error(
            "RATE_LIMITED",
            f"Rate limit exceeded ({RATE_LIMIT_PER_MIN} analyses per minute).",
            status=429,
        )
    payload = SkillGapAnalyzeSchema.model_validate(request.get_json(silent=True) or {})
    target = payload.target or payload.target_role_soc
    models_dir = current_app.config.get("MODELS_DIR")
    try:
        res = analyze_skillgap(
            user_id=user_id,
            db=get_db(),
            resume_id=payload.resume_id,
            target=target,
            weeks=payload.weeks,
            hours_per_week=payload.hours_per_week,
            self_ratings=payload.self_ratings,
            ecosystem=payload.ecosystem,
            models_dir=models_dir,
        )
        return jsonify(res), 200
    except SkillGapError as exc:
        return api_error(exc.code, exc.message, status=exc.status)


@skillgap_bp.get("/latest")
@jwt_required()
def get_latest():
    user_id = get_jwt_identity()
    res = get_latest_skillgap(user_id, get_db())
    if res is None:
        return jsonify({"analysis": None}), 200
    return jsonify(res), 200


@skillgap_bp.patch("/roadmap/<roadmap_id>/tasks/<task_id>")
@jwt_required()
def patch_task(roadmap_id: str, task_id: str):
    user_id = get_jwt_identity()
    payload = TaskToggleSchema.model_validate(request.get_json(silent=True) or {})
    try:
        return jsonify(toggle_roadmap_task(user_id, roadmap_id, task_id, payload.done, get_db())), 200
    except SkillGapError as exc:
        return api_error(exc.code, exc.message, status=exc.status)


@skillgap_bp.post("/skills/learned")
@jwt_required()
def post_learned():
    user_id = get_jwt_identity()
    payload = LearnedSkillSchema.model_validate(request.get_json(silent=True) or {})
    models_dir = current_app.config.get("MODELS_DIR")
    try:
        return jsonify(mark_skill_learned(user_id, payload.skill, get_db(), models_dir=models_dir)), 200
    except SkillGapError as exc:
        return api_error(exc.code, exc.message, status=exc.status)


@skillgap_bp.post("/roadmap/<roadmap_id>/regenerate")
@jwt_required()
def post_regenerate(roadmap_id: str):
    user_id = get_jwt_identity()
    payload = RegenerateSchema.model_validate(request.get_json(silent=True) or {})
    models_dir = current_app.config.get("MODELS_DIR")
    try:
        res = regenerate_roadmap(
            user_id=user_id,
            roadmap_id=roadmap_id,
            weeks=payload.weeks,
            hours_per_week=payload.hours_per_week,
            db=get_db(),
            models_dir=models_dir,
        )
        return jsonify(res), 200
    except SkillGapError as exc:
        return api_error(exc.code, exc.message, status=exc.status)

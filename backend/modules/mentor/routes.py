"""Mentor Agent routes."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Literal

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from pydantic import BaseModel, Field

from app.errors import api_error
from app.extensions import get_db
from modules.mentor import config, service

mentor_bp = Blueprint("mentor", __name__)

_MENTOR_CALLS: dict[str, deque[float]] = defaultdict(deque)


def _check_rate_limit(user_id: str) -> bool:
    now = time.monotonic()
    q = _MENTOR_CALLS[user_id]
    while q and now - q[0] > 60.0:
        q.popleft()
    if len(q) >= config.RATE_LIMIT_PER_MIN:
        return False
    q.append(now)
    return True


class FeedbackSchema(BaseModel):
    action_id: str = Field(min_length=3, max_length=64)
    status: Literal["dismissed", "snoozed", "done"]
    snooze_hours: int | None = Field(default=None, ge=1, le=168)


class SettingsSchema(BaseModel):
    use_llm: bool | None = None
    snooze_hours: int | None = Field(default=None, ge=1, le=168)


@mentor_bp.post("/next")
@jwt_required()
def mentor_next():
    user_id = get_jwt_identity()
    if not _check_rate_limit(user_id):
        return api_error("RATE_LIMITED", "Too many mentor requests. Please wait a minute.", status=429)
    body = request.get_json(silent=True) or {}
    force = bool(body.get("force", False))
    db = get_db()
    return jsonify(service.get_next_recommendation(user_id, db, force_refresh=force)), 200


@mentor_bp.post("/feedback")
@jwt_required()
def mentor_feedback():
    user_id = get_jwt_identity()
    payload = FeedbackSchema.model_validate(request.get_json(silent=True) or {})
    db = get_db()
    try:
        res = service.submit_feedback(
            user_id,
            payload.action_id,
            payload.status,
            snooze_hours=payload.snooze_hours,
            db=db,
        )
    except KeyError:
        return api_error("NOT_FOUND", "Mentor action not found.", status=404)
    return jsonify(res), 200


@mentor_bp.get("/log")
@jwt_required()
def mentor_log():
    user_id = get_jwt_identity()
    limit_raw = request.args.get("limit", "20")
    try:
        limit = max(1, min(100, int(limit_raw)))
    except ValueError:
        return api_error("VALIDATION_ERROR", "limit must be an integer.", status=400, fields={"limit": "must be integer"})
    db = get_db()
    return jsonify({"items": service.get_mentor_log(user_id, db, limit=limit)}), 200


@mentor_bp.get("/weekly-plan")
@jwt_required()
def mentor_weekly_plan():
    user_id = get_jwt_identity()
    db = get_db()
    return jsonify({"items": service.get_weekly_plan(user_id, db)}), 200


@mentor_bp.put("/settings")
@jwt_required()
def mentor_settings():
    user_id = get_jwt_identity()
    payload = SettingsSchema.model_validate(request.get_json(silent=True) or {})
    db = get_db()
    res = service.update_mentor_settings(user_id, use_llm=payload.use_llm, snooze_hours=payload.snooze_hours, db=db)
    return jsonify(res), 200

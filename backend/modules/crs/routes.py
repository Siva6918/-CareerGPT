"""Candidate Readiness Score (Module 5) routes."""

from __future__ import annotations

import time
from collections import defaultdict, deque

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from pydantic import BaseModel

from app.errors import api_error
from app.extensions import get_db
from modules.crs import config, service

crs_bp = Blueprint("crs", __name__)

_RECOMPUTE_CALLS: dict[str, deque[float]] = defaultdict(deque)


def _check_recompute_rate_limit(user_id: str) -> bool:
    now = time.monotonic()
    q = _RECOMPUTE_CALLS[user_id]
    while q and now - q[0] > 60.0:
        q.popleft()
    if len(q) >= config.RECOMPUTE_RATE_LIMIT_PER_MIN:
        return False
    q.append(now)
    return True


class PilotConsentSchema(BaseModel):
    contribute: bool


@crs_bp.get("/crs")
@jwt_required()
def get_crs():
    user_id = get_jwt_identity()
    db = get_db()
    return jsonify(service.compute_crs(user_id, db)), 200


@crs_bp.post("/crs/recompute")
@jwt_required()
def recompute_crs():
    user_id = get_jwt_identity()
    if not _check_recompute_rate_limit(user_id):
        return api_error("RATE_LIMITED", "Too many CRS recompute requests. Please wait a minute.", status=429)
    db = get_db()
    return jsonify(service.recompute_and_store(user_id, db)), 200


@crs_bp.get("/crs/history")
@jwt_required()
def get_crs_history():
    user_id = get_jwt_identity()
    limit_raw = request.args.get("limit", "20")
    try:
        limit = max(1, min(100, int(limit_raw)))
    except ValueError:
        return api_error("VALIDATION_ERROR", "limit must be an integer.", status=400, fields={"limit": "must be integer"})
    db = get_db()
    return jsonify({"history": service.get_history(user_id, db, limit=limit)}), 200


@crs_bp.get("/crs/methodology")
@jwt_required()
def get_crs_methodology():
    return jsonify(service.get_methodology()), 200


@crs_bp.put("/crs/pilot-consent")
@jwt_required()
def put_pilot_consent():
    user_id = get_jwt_identity()
    body = request.get_json(silent=True) or {}
    payload = PilotConsentSchema.model_validate(body)
    db = get_db()
    res = service.set_pilot_consent(user_id, payload.contribute, db)
    return jsonify(res), 200


@crs_bp.delete("/crs/pilot-data")
@jwt_required()
def delete_my_pilot_data():
    user_id = get_jwt_identity()
    db = get_db()
    res = service.delete_pilot_data(user_id, db)
    return jsonify(res), 200

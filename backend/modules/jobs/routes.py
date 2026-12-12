"""Job Recommender routes (Module 4)."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Any

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from pydantic import BaseModel, Field

from app.errors import api_error
from app.extensions import get_db
from modules.jobs.config import DEFAULT_K, MAX_K, RATE_LIMIT_PER_MIN
from modules.jobs.service import (
    JobServiceError,
    get_facets,
    get_job_detail,
    list_saved_jobs,
    recommend_jobs_for_user,
    save_job,
    unsave_job,
)

jobs_bp = Blueprint("jobs", __name__)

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


class JobFiltersSchema(BaseModel):
    experience: str | None = Field(default=None, max_length=60)
    work_type: str | None = Field(default=None, max_length=60)
    remote: bool = False
    location_query: str | None = Field(default=None, max_length=120)


class JobRecommendSchema(BaseModel):
    resume_id: str | None = Field(default=None, max_length=120)
    track: str | None = Field(default=None, max_length=120)
    k: int = Field(default=DEFAULT_K, ge=1, le=MAX_K)
    filters: JobFiltersSchema = Field(default_factory=JobFiltersSchema)
    skills: list[str] | None = Field(default=None, max_length=40)


class SaveJobSchema(BaseModel):
    job_id: str = Field(min_length=1, max_length=64)
    job: dict[str, Any] | None = None


@jobs_bp.post("/recommend")
@jwt_required()
def post_recommend():
    user_id = get_jwt_identity()
    if not _check_rate_limit(user_id):
        return api_error(
            "RATE_LIMITED",
            f"Rate limit exceeded ({RATE_LIMIT_PER_MIN} requests per minute).",
            status=429,
        )
    payload = JobRecommendSchema.model_validate(request.get_json(silent=True) or {})
    models_dir = current_app.config.get("MODELS_DIR")
    try:
        data = recommend_jobs_for_user(
            user_id=user_id,
            db=get_db(),
            resume_id=payload.resume_id,
            track=payload.track,
            k=payload.k,
            filters=payload.filters.model_dump(),
            override_skills=payload.skills,
            models_dir=models_dir,
        )
        return jsonify(data), 200
    except JobServiceError as exc:
        return api_error(exc.code, exc.message, status=exc.status)


@jobs_bp.get("/facets")
@jwt_required()
def get_jobs_facets():
    models_dir = current_app.config.get("MODELS_DIR")
    return jsonify(get_facets(models_dir=models_dir)), 200


@jobs_bp.get("/saved")
@jwt_required()
def get_saved_jobs():
    user_id = get_jwt_identity()
    models_dir = current_app.config.get("MODELS_DIR")
    return jsonify({"jobs": list_saved_jobs(user_id, get_db(), models_dir=models_dir)}), 200


@jobs_bp.post("/saved")
@jwt_required()
def post_save_job():
    user_id = get_jwt_identity()
    payload = SaveJobSchema.model_validate(request.get_json(silent=True) or {})
    models_dir = current_app.config.get("MODELS_DIR")
    try:
        return jsonify(save_job(user_id, payload.job_id, get_db(), models_dir=models_dir, job_data=payload.job)), 200
    except JobServiceError as exc:
        return api_error(exc.code, exc.message, status=exc.status)


@jobs_bp.delete("/saved/<job_id>")
@jwt_required()
def delete_saved_job(job_id: str):
    user_id = get_jwt_identity()
    return jsonify(unsave_job(user_id, job_id, get_db())), 200


@jobs_bp.get("/<job_id>")
@jwt_required()
def get_one_job(job_id: str):
    user_id = get_jwt_identity()
    models_dir = current_app.config.get("MODELS_DIR")
    detail = get_job_detail(job_id, user_id=user_id, db=get_db(), models_dir=models_dir)
    if detail is None:
        return api_error("JOB_NOT_FOUND", "Job posting not found.", status=404)
    return jsonify(detail), 200


live_jobs_bp = Blueprint("live_jobs", __name__)


@live_jobs_bp.get("")
@live_jobs_bp.get("/")
@jwt_required()
def get_live_jobs_route():
    from modules.jobs.live_jobs import search_live_jobs

    q = str(request.args.get("q") or "software developer").strip()[:100]
    location = str(request.args.get("location") or "").strip()[:100]
    remote = str(request.args.get("remote") or "").lower() == "true"
    try:
        jobs = search_live_jobs(q=q, location=location, remote=remote)
        return jsonify({
            "jobs": jobs,
            "attribution": {"text": "Jobs by Adzuna", "url": "https://www.adzuna.in"},
        }), 200
    except Exception:
        return api_error("LIVE_JOBS_UNAVAILABLE", "Jobs are unavailable right now. Please try again.", status=502)

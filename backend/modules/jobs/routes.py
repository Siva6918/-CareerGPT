"""Job Recommender routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from pydantic import BaseModel, Field

from modules.jobs.service import recommend_jobs_mock

jobs_bp = Blueprint("jobs", __name__)


class JobRecommendSchema(BaseModel):
    resume_id: str = Field(min_length=1, max_length=120)
    k: int = Field(default=10, ge=1, le=50)


@jobs_bp.post("/recommend")
@jwt_required()
def recommend_jobs():
    payload = JobRecommendSchema.model_validate(request.get_json(silent=True) or {})
    return jsonify(recommend_jobs_mock(payload.resume_id, payload.k)), 200

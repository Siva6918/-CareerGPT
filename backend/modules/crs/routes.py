"""Mock CRS service and routes (Step 2)."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import get_db

crs_bp = Blueprint("crs", __name__)


def get_crs_mock(user_id: str) -> dict[str, Any]:
    cgpa = 8.4
    db = get_db()
    if db is not None:
        profile = db["profiles"].find_one({"user_id": user_id}, {"_id": 0, "cgpa": 1})
        if profile and profile.get("cgpa") is not None:
            cgpa = float(profile["cgpa"])

    return {
        "mock": True,
        "crs": 78,
        "label": "Placement Ready (Good)",
        "features": {
            "ats": 76,
            "answer_quality": 80,
            "composure": 84,
            "skill_gap_ratio": 0.32,
            "cgpa": cgpa,
        },
        "contributions": [
            {"feature": "answer_quality", "delta_pct": 12.5},
            {"feature": "ats", "delta_pct": 9.0},
            {"feature": "composure", "delta_pct": 7.5},
            {"feature": "cgpa", "delta_pct": 6.0},
            {"feature": "skill_gap_ratio", "delta_pct": -5.0},
        ],
        "history": [
            {"date": "2026-12-01", "crs": 66},
            {"date": "2026-12-05", "crs": 72},
            {"date": "2026-12-10", "crs": 78},
        ],
    }


@crs_bp.get("/crs")
@jwt_required()
def get_crs():
    user_id = get_jwt_identity()
    return jsonify(get_crs_mock(user_id)), 200

"""Mock Mentor Agent service and routes (Step 2)."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

mentor_bp = Blueprint("mentor", __name__)


def get_mentor_next_mock(user_id: str) -> dict[str, Any]:
    _ = user_id
    return {
        "mock": True,
        "weakest_dimension": "skill_gap_ratio",
        "reason": "Your skill gap ratio (32%) is holding back your CRS more than your composure (84) or ATS score (76).",
        "action": {
            "type": "update_roadmap",
            "payload": {"focus": "System Design Basics", "weeks": 4},
        },
        "message": "Let's knock out two core backend skills this week — start with your 4-week roadmap and re-run your ATS check after adding a Dockerized project!",
    }


@mentor_bp.post("/next")
@jwt_required()
def mentor_next():
    user_id = get_jwt_identity()
    return jsonify(get_mentor_next_mock(user_id)), 200

"""Configuration and constants for the Mentor Agent."""

from __future__ import annotations

EFFORT_WEIGHTS: dict[str, float] = {
    "complete_profile": 0.8,
    "fix_resume": 1.0,
    "explore_jobs": 1.0,
    "maintain": 1.0,
    "update_roadmap": 1.5,
    "practice_interview": 1.8,
    "follow_roadmap": 2.2,
}

ACTION_META: dict[str, dict[str, str]] = {
    "complete_profile": {
        "route": "/app/profile",
        "label": "Complete Profile",
        "target_feature": "academics",
    },
    "fix_resume": {
        "route": "/app/resume",
        "label": "Improve Resume ATS",
        "target_feature": "ats_score",
    },
    "practice_interview": {
        "route": "/app/interview",
        "label": "Practice Mock Interview",
        "target_feature": "answer_quality",
    },
    "update_roadmap": {
        "route": "/app/skillgap",
        "label": "Analyze Skill Gap",
        "target_feature": "skill_readiness",
    },
    "follow_roadmap": {
        "route": "/app/skillgap",
        "label": "Continue Roadmap",
        "target_feature": "skill_readiness",
    },
    "explore_jobs": {
        "route": "/app/jobs",
        "label": "Explore Matching Jobs",
        "target_feature": "jobs",
    },
    "maintain": {
        "route": "/app/crs",
        "label": "Review Readiness",
        "target_feature": "crs",
    },
}

EVENT_ACTION_MAP: dict[str, set[str]] = {
    "ats": {"fix_resume"},
    "interview": {"practice_interview"},
    "skillgap": {"update_roadmap", "follow_roadmap"},
    "roadmap_progress": {"follow_roadmap"},
    "profile": {"complete_profile"},
    "jobs": {"explore_jobs"},
}

STALLED_ROADMAP_DAYS = 7
COOLDOWN_HOURS = 24
DEFAULT_SNOOZE_HOURS = 24
EXPIRE_DAYS = 7
CACHE_TTL_SECONDS = 600
RATE_LIMIT_PER_MIN = 30

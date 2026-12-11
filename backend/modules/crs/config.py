"""Configuration, normalization rules, and paths for Module 5 (CRS)."""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent

_REPO_SCHEMA = REPO_ROOT / "ml-notebooks" / "crs_schema.json"
_BUNDLED_SCHEMA = Path(__file__).resolve().parent / "crs_schema.json"
SCHEMA_PATH = _REPO_SCHEMA if _REPO_SCHEMA.exists() else _BUNDLED_SCHEMA
MODELS_DIR = Path(os.getenv("MODELS_DIR", str(REPO_ROOT / "resources" / "models")))
if not MODELS_DIR.is_absolute():
    MODELS_DIR = (BACKEND_DIR / MODELS_DIR).resolve()

MULTIMODAL_MODEL_PATH = MODELS_DIR / "crs_multimodal.joblib"
MULTIMODAL_FEATURES_PATH = MODELS_DIR / "crs_multimodal_features.json"
MULTIMODAL_RESULTS_PATH = REPO_ROOT / "docs" / "results" / "crs_multimodal_results.csv"
BASELINE_RESULTS_PATH = REPO_ROOT / "docs" / "results" / "crs_baseline_results.csv"

CORE_FEATURES: tuple[str, ...] = (
    "ats_score",
    "answer_quality",
    "composure",
    "skill_readiness",
    "academics",
)

PROVISIONAL_WEIGHTS: dict[str, float] = {
    "ats_score": 0.2,
    "answer_quality": 0.2,
    "composure": 0.2,
    "skill_readiness": 0.2,
    "academics": 0.2,
}

MIN_CORE_FEATURES = 2
MIN_PILOT_CORE_FEATURES = 4
STALE_DAYS = 30
HISTORY_MIN_INTERVAL_SECONDS = 3600
PILOT_MIN_INTERVAL_SECONDS = 86400
RECOMPUTE_RATE_LIMIT_PER_MIN = 20

BANDS: tuple[tuple[int, str], ...] = (
    (80, "Interview ready"),
    (60, "Getting ready"),
    (40, "Building"),
    (0, "Early stage"),
)

FEATURE_META: dict[str, dict[str, str]] = {
    "ats_score": {
        "label": "Resume ATS",
        "route": "/app/resume",
        "cta": "Improve Resume ATS",
        "unlock": "Analyze your resume",
        "source": "Module 1 (Resume ATS)",
    },
    "answer_quality": {
        "label": "Interview Answers",
        "route": "/app/interview",
        "cta": "Practice Mock Interview",
        "unlock": "Complete a mock interview",
        "source": "Module 2 (Mock Interview)",
    },
    "composure": {
        "label": "Interview Composure",
        "route": "/app/interview",
        "cta": "Practice Camera Interview",
        "unlock": "Complete a video mock interview",
        "source": "Module 2 (Emotion CNN)",
    },
    "skill_readiness": {
        "label": "Skill Readiness",
        "route": "/app/skillgap",
        "cta": "Close Skill Gap",
        "unlock": "Run Skill Gap analysis",
        "source": "Module 3 (Skill Gap)",
    },
    "academics": {
        "label": "Academics & Experience",
        "route": "/app/profile",
        "cta": "Update Academic Profile",
        "unlock": "Complete academic profile",
        "source": "Profile (CGPA, backlogs, internships)",
    },
    "coding_solved": {
        "label": "Coding Practice",
        "route": "/app/profile",
        "cta": "Sync Coding Profiles",
        "unlock": "Connect LeetCode/Codeforces/GitHub",
        "source": "Profile (Coding Integrations)",
    },
}


def get_band_label(crs: int | None) -> str | None:
    if crs is None:
        return None
    for threshold, label in BANDS:
        if crs >= threshold:
            return label
    return "Early stage"


def clamp01(val: float) -> float:
    return max(0.0, min(1.0, float(val)))


def normalize_ats(score: float) -> float:
    return round(clamp01(float(score) / 100.0), 4)


def normalize_answer_quality(
    dimension_means: dict[str, float] | None,
    answer_quality_pct: float | None = None,
) -> float | None:
    dims = ("correctness", "completeness", "relevance", "clarity")
    if isinstance(dimension_means, dict):
        vals = [float(dimension_means[d]) for d in dims if dimension_means.get(d) is not None]
        if len(vals) == 4:
            return round(clamp01((sum(vals) / 4.0) / 10.0), 4)
    if answer_quality_pct is not None:
        return round(clamp01(float(answer_quality_pct) / 100.0), 4)
    return None


def normalize_composure(composure: float | None) -> float | None:
    if composure is None:
        return None
    return round(clamp01(float(composure) / 100.0), 4)


def normalize_skill_readiness(gap_ratio: float) -> float:
    return round(clamp01(1.0 - float(gap_ratio)), 4)


def normalize_academics(cgpa: float, backlogs: int = 0, internships: int = 0) -> float:
    """CGPA (0-10 -> 0-1) - 0.1 per backlog (floor 0) + 0.05 per internship (cap +0.1)."""
    base = clamp01(float(cgpa) / 10.0)
    penalty = 0.1 * max(0, int(backlogs))
    bonus = min(0.1, 0.05 * max(0, int(internships)))
    return round(clamp01(base - penalty + bonus), 4)

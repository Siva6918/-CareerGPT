"""ATS scoring weights, calibration constants, and parser/OCR limits."""

from __future__ import annotations

# Component weights (must sum to 1.0)
ATS_WEIGHTS = {
    "skill_coverage": 0.50,
    "semantic_match": 0.25,
    "section_completeness": 0.15,
    "format_quality": 0.10,
}

# Semantic similarity calibration bounds (updated by backend/scripts/validate_ats.py)
SEMANTIC_SIM_LOW = 0.1695
SEMANTIC_SIM_HIGH = 0.3909

# Parsing & OCR limits
MAX_PAGES = 8
MAX_OCR_PAGES = 4
PARSE_TIMEOUT_SEC = 20
OCR_TIMEOUT_SEC = 60
OCR_MAX_CONCURRENT = 2
MIN_EXTRACTABLE_CHARS_PER_PAGE = 100
MIN_OCR_CONFIDENCE = 50.0
MIN_OCR_CHARS = 200
RATE_LIMIT_PER_MIN = 10
MIN_JD_WORDS = 50
PREVIEW_CHARS = 1500
MAX_REQUIRED_TECH_SKILLS = 20
DEFAULT_TARGET_MODE = "track"  # "track" (market postings) or "onet" (O*NET occupation)

CORE_TECH_CATEGORIES = [
    "Object or component oriented development software",
    "Web platform development software",
    "Development environment software",
    "Data base management system software",
    "Data base user interface and query software",
    "Application server software",
    "Operating system software",
    "Cloud-based data access and sharing software",
]

ACTION_VERBS = {
    "accelerated", "achieved", "architected", "automated", "built", "configured",
    "created", "debugged", "delivered", "deployed", "designed", "developed",
    "engineered", "enhanced", "established", "evaluated", "executed", "implemented",
    "improved", "increased", "integrated", "launched", "led", "managed", "migrated",
    "modeled", "optimized", "orchestrated", "parsed", "reduced", "refactored",
    "researched", "resolved", "scaled", "shipped", "streamlined", "tested", "trained",
}

WEAK_PHRASES = [
    "worked on",
    "responsible for",
    "helped with",
    "helped in",
    "assisted in",
    "handled",
]

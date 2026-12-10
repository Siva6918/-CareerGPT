"""Configuration for Module 4 (Semantic Job Recommender)."""

from __future__ import annotations

HYBRID_WEIGHTS = {
    "semantic": 0.60,
    "skill_overlap": 0.40,
}

# Calibrated by backend/scripts/validate_jobs.py on held-out Kaggle resumes
SEMANTIC_SIM_LOW = 0.5735
SEMANTIC_SIM_HIGH = 0.7311

FAISS_TOP_K = 100
MAX_PER_COMPANY_TOP10 = 2
DEFAULT_K = 10
MAX_K = 30
RATE_LIMIT_PER_MIN = 30

FRESHER_EXPERIENCE_LEVELS = {"internship", "entry level", "associate"}
FRESHER_TITLE_KEYWORDS = (
    "intern",
    "junior",
    "jr",
    "trainee",
    "fresher",
    "graduate",
    "grad",
    "associate",
    "entry",
)

DATASET_NOTE = "Sample dataset: LinkedIn postings 2023-24, mostly US"

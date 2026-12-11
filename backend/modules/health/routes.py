"""Health check blueprint."""

from __future__ import annotations

import os
from pathlib import Path

from flask import Blueprint, jsonify

import llm_client
from app.extensions import check_db_health
from modules.resume.parser import is_tesseract_available

health_bp = Blueprint("health", __name__)

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_MODELS_DIR = (_BACKEND_ROOT.parent / "resources" / "models").resolve()


def _models_dir() -> Path:
    raw = os.getenv("MODELS_DIR", "").strip()
    if not raw:
        return _DEFAULT_MODELS_DIR
    p = Path(raw)
    return p if p.is_absolute() else (_BACKEND_ROOT / p).resolve()


@health_bp.get("/health")
def get_health():
    models_dir = _models_dir()
    providers = [p["name"] for p in llm_client.get_configured_providers()]

    # Non-blocking asset/warmup checks
    from modules.interview import stt as interview_stt

    warmup = interview_stt.get_warmup_status()
    try:
        whisper_ok = Path(interview_stt.resolve_whisper_model_ref()).exists() or warmup.get("whisper") == "ready"
    except Exception:
        whisper_ok = False
    try:
        vosk_ok = interview_stt.resolve_vosk_model_dir().exists() or warmup.get("vosk") == "ready"
    except Exception:
        vosk_ok = False

    emotion_ok = (models_dir / "emotion_cnn.tflite").exists() or (models_dir / "emotion_cnn.keras").exists()
    faiss_ok = (models_dir / "skills.faiss").exists() and (models_dir / "jobs.faiss").exists()
    ocr_ok = is_tesseract_available()
    db_status = check_db_health()

    from app import get_app_warmup_status

    app_warmup = get_app_warmup_status()
    is_warming = any(v == "loading" for v in app_warmup.values()) or warmup.get("status") == "loading"
    overall_status = "degraded" if db_status != "up" else ("warming" if is_warming else "ok")

    return (
        jsonify(
            {
                "status": overall_status,
                "db": db_status,
                "ocr": "up" if ocr_ok else "down",
                "tesseract": "up" if ocr_ok else "down",
                "llm": {"status": "up" if providers else "down", "providers": providers},
                "whisper": "up" if whisper_ok else "down",
                "vosk": "up" if vosk_ok else "down",
                "emotion_model": "up" if emotion_ok else "down",
                "faiss_indexes": "up" if faiss_ok else "down",
                "warmup": {**app_warmup, "stt_detail": warmup.get("status", "idle")},
                "version": "0.3.0",
            }
        ),
        200,
    )

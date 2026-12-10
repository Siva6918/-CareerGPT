"""Health check blueprint."""

from __future__ import annotations

from flask import Blueprint, jsonify

from app.extensions import check_db_health
from modules.resume.parser import is_tesseract_available

health_bp = Blueprint("health", __name__)


@health_bp.get("/health")
def get_health():
    return (
        jsonify(
            {
                "status": "ok",
                "db": check_db_health(),
                "ocr": "up" if is_tesseract_available() else "down",
                "version": "0.3.0",
            }
        ),
        200,
    )

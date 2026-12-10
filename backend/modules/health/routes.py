"""Health check blueprint."""

from __future__ import annotations

from flask import Blueprint, jsonify

from app.extensions import check_db_health

health_bp = Blueprint("health", __name__)


@health_bp.get("/health")
def get_health():
    return jsonify({"status": "ok", "db": check_db_health(), "version": "0.2.0"}), 200

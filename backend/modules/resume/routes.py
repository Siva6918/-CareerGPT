"""Resume ATS routes."""

from __future__ import annotations

from pathlib import Path

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from app.errors import api_error
from modules.resume.service import analyze_resume_mock

resume_bp = Blueprint("resume", __name__)

ALLOWED_EXTENSIONS = {".pdf", ".docx"}


@resume_bp.post("/analyze")
@jwt_required()
def analyze_resume():
    file = request.files.get("file")
    if file is None or not file.filename:
        return api_error(
            "VALIDATION_ERROR",
            "Resume file is required.",
            status=400,
            fields={"file": "PDF or DOCX file is required"},
        )

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return api_error(
            "VALIDATION_ERROR",
            "Unsupported file type. Upload a PDF or DOCX.",
            status=400,
            fields={"file": "must be .pdf or .docx"},
        )

    target_role_soc = (request.form.get("target_role_soc") or "").strip() or None
    jd_text = (request.form.get("jd_text") or "").strip() or None
    if not target_role_soc and not jd_text:
        return api_error(
            "VALIDATION_ERROR",
            "Provide either target_role_soc or jd_text.",
            status=400,
            fields={"target_role_soc": "required when jd_text is empty"},
        )

    return jsonify(analyze_resume_mock(file.filename, target_role_soc, jd_text)), 200

"""Resume ATS routes (Module 1)."""

from __future__ import annotations

import io
import threading
import time
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from flask import Blueprint, current_app, jsonify, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required
from pydantic import BaseModel, Field

from app.errors import api_error
from modules.resume.config import PARSE_TIMEOUT_SEC, RATE_LIMIT_PER_MIN
from modules.resume.parser import ResumeParseError
from modules.resume.service import (
    analyze_resume,
    apply_skills_to_profile,
    delete_resume_for_owner,
    get_analysis_for_owner,
    get_history_for_owner,
    get_resume_file_for_owner,
    list_resumes,
)

resume_bp = Blueprint("resume", __name__)

_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_EXECUTOR = ThreadPoolExecutor(max_workers=4)


def _check_rate_limit(user_id: str) -> bool:
    now = time.monotonic()
    with _RATE_LOCK:
        q = _RATE_BUCKETS[user_id]
        while q and now - q[0] > 60.0:
            q.popleft()
        if len(q) >= RATE_LIMIT_PER_MIN:
            return False
        q.append(now)
        return True


class ApplySkillsSchema(BaseModel):
    skills: list[str] = Field(min_length=1, max_length=100)


@resume_bp.post("/analyze")
@jwt_required()
def post_analyze():
    user_id = get_jwt_identity()
    if not _check_rate_limit(user_id):
        return api_error(
            "RATE_LIMITED",
            f"Rate limit exceeded ({RATE_LIMIT_PER_MIN} analyses per minute).",
            status=429,
        )

    raw_bytes: bytes | None = None
    filename: str | None = None
    content_type: str | None = None
    resume_id: str | None = None
    target_role_soc: str | None = None
    jd_text: str | None = None

    if request.content_type and "multipart/form-data" in request.content_type:
        file = request.files.get("file")
        if file and file.filename:
            raw_bytes = file.read()
            filename = file.filename
            content_type = file.content_type
        resume_id = (request.form.get("resume_id") or "").strip() or None
        target_role_soc = (request.form.get("target_role_soc") or "").strip() or None
        jd_text = (request.form.get("jd_text") or "").strip() or None
    else:
        body = request.get_json(silent=True) or {}
        resume_id = (body.get("resume_id") or "").strip() or None
        target_role_soc = (body.get("target_role_soc") or "").strip() or None
        jd_text = (body.get("jd_text") or "").strip() or None

    models_dir = current_app.config.get("MODELS_DIR")
    future = _EXECUTOR.submit(
        analyze_resume,
        user_id,
        raw_bytes,
        filename,
        content_type,
        resume_id,
        target_role_soc,
        jd_text,
        models_dir,
    )
    try:
        result = future.result(timeout=PARSE_TIMEOUT_SEC + 45)
        return jsonify(result), 200
    except FuturesTimeoutError:
        return api_error("PARSE_TIMEOUT", "Resume analysis timed out.", status=504)
    except ResumeParseError as exc:
        return api_error(exc.code, exc.message, status=exc.status, fields=exc.fields)


@resume_bp.get("/list")
@jwt_required()
def get_list():
    user_id = get_jwt_identity()
    return jsonify({"resumes": list_resumes(user_id)}), 200


@resume_bp.get("/<resume_id>/file")
@jwt_required()
def get_file(resume_id: str):
    user_id = get_jwt_identity()
    res = get_resume_file_for_owner(user_id, resume_id)
    if not res:
        return api_error("NOT_FOUND", "Resume file not found.", status=404)
    data, fname, ctype = res
    return send_file(io.BytesIO(data), mimetype=ctype, as_attachment=True, download_name=fname)


@resume_bp.delete("/<resume_id>")
@jwt_required()
def delete_resume(resume_id: str):
    user_id = get_jwt_identity()
    ok = delete_resume_for_owner(user_id, resume_id)
    if not ok:
        return api_error("NOT_FOUND", "Resume not found.", status=404)
    return jsonify({"deleted": True, "resume_id": resume_id}), 200


@resume_bp.get("/analysis/<analysis_id>")
@jwt_required()
def get_analysis(analysis_id: str):
    user_id = get_jwt_identity()
    doc = get_analysis_for_owner(user_id, analysis_id)
    if not doc:
        return api_error("NOT_FOUND", "Analysis not found.", status=404)
    return jsonify(doc), 200


@resume_bp.get("/history")
@jwt_required()
def get_history():
    user_id = get_jwt_identity()
    return jsonify({"history": get_history_for_owner(user_id)}), 200


@resume_bp.post("/<resume_id>/apply-skills")
@jwt_required()
def post_apply_skills(resume_id: str):
    user_id = get_jwt_identity()
    payload = ApplySkillsSchema.model_validate(request.get_json(silent=True) or {})
    res = apply_skills_to_profile(user_id, resume_id, payload.skills)
    if not res:
        return api_error("NOT_FOUND", "Resume not found.", status=404)
    return jsonify(res), 200

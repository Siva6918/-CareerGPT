"""Mock Interview HTTP + Socket.IO routes (Module 2)."""

from __future__ import annotations

import base64
import threading
import time
from collections import defaultdict, deque
from typing import Literal

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import decode_token, get_jwt_identity, jwt_required
from flask_socketio import emit
from pydantic import BaseModel, Field

from app.errors import api_error
from app.extensions import get_db
from modules.interview.emotion import get_emotion_predictor
from modules.interview.service import (
    InterviewError,
    append_emotion_frame,
    delete_session,
    finish_interview,
    get_report,
    list_sessions,
    start_interview,
    submit_answer,
)
from modules.interview.stt import (
    LiveVoskSession,
    STTError,
    start_warmup,
    transcribe_audio_bytes,
    transcribe_for_stt_lab,
)

interview_bp = Blueprint("interview", __name__)

_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_SID_USERS: dict[str, str] = {}
_SID_BUSY: set[str] = set()
_BUSY_LOCK = threading.Lock()
_VOSK_SESSIONS: dict[str, LiveVoskSession] = {}
_AUDIO_BUSY: set[str] = set()
_AUDIO_LOCK = threading.Lock()


def _check_rate_limit(user_id: str, limit: int = 30) -> bool:
    now = time.monotonic()
    with _RATE_LOCK:
        q = _RATE_BUCKETS[user_id]
        while q and now - q[0] > 60.0:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True


class StartInterviewSchema(BaseModel):
    target_role_soc: str | None = Field(default=None, max_length=120)
    track: str | None = Field(default=None, max_length=120)
    type: Literal["technical", "hr", "mixed"] = "mixed"
    num_questions: int = Field(default=5, ge=3, le=10)
    difficulty_start: int = Field(default=1, ge=1, le=3)
    mode: Literal["video_audio", "audio_only", "text_only"] = "video_audio"
    focus_area: str | None = Field(default=None, max_length=80)


class AnswerSchema(BaseModel):
    session_id: str = Field(min_length=1, max_length=120)
    question_id: str = Field(min_length=1, max_length=120)
    transcript: str = Field(default="", max_length=12000)
    skipped: bool = False


class FinishSchema(BaseModel):
    session_id: str = Field(min_length=1, max_length=120)


@interview_bp.post("/warmup")
@jwt_required()
def post_warmup():
    return jsonify(start_warmup()), 200


@interview_bp.post("/start")
@jwt_required()
def post_start():
    user_id = get_jwt_identity()
    if not _check_rate_limit(user_id, 20):
        return api_error("RATE_LIMITED", "Rate limit exceeded.", status=429)
    payload = StartInterviewSchema.model_validate(request.get_json(silent=True) or {})
    target = payload.track or payload.target_role_soc
    try:
        res = start_interview(
            user_id=user_id,
            db=get_db(),
            target=target,
            interview_type=payload.type,
            num_questions=payload.num_questions,
            difficulty_start=payload.difficulty_start,
            mode=payload.mode,
            focus_area=payload.focus_area,
            models_dir=current_app.config.get("MODELS_DIR"),
        )
        return jsonify(res), 200
    except InterviewError as exc:
        return api_error(exc.code, exc.message, status=exc.status)


@interview_bp.post("/transcribe")
@jwt_required()
def post_transcribe():
    user_id = get_jwt_identity()
    if not _check_rate_limit(user_id, 30):
        return api_error("RATE_LIMITED", "Rate limit exceeded.", status=429)
    session_id = request.form.get("session_id", "").strip()
    question_id = request.form.get("question_id", "").strip()
    if not session_id or not question_id:
        return api_error("VALIDATION_ERROR", "session_id and question_id are required.", status=400)
    db = get_db()
    sess = None
    if db is not None:
        sess = db["interview_sessions"].find_one({"session_id": session_id, "owner_id": user_id})
        if not sess:
            return api_error("SESSION_NOT_FOUND", "Interview session not found.", status=404)
    file = request.files.get("audio")
    if file is None:
        return api_error("VALIDATION_ERROR", "audio file is required.", status=400)
    raw = file.read()
    vosk_fallback = request.form.get("vosk_fallback", "").strip() or None

    # Build short vocabulary biasing hint from role skills + current question
    terms: list[str] = []
    if sess:
        for s in (sess.get("student_skills") or [])[:8]:
            if s and s not in terms:
                terms.append(str(s))
        for s in (sess.get("missing_skills") or [])[:4]:
            if s and s not in terms:
                terms.append(str(s))
        for q in sess.get("questions") or []:
            if q.get("id") == question_id and q.get("skill_tag"):
                tag = str(q["skill_tag"])
                if tag not in terms:
                    terms.insert(0, tag)
    hotwords = ", ".join(terms[:12]) if terms else None
    initial_prompt = f"Technical interview answer about {hotwords}." if hotwords else None

    try:
        return (
            jsonify(
                transcribe_audio_bytes(
                    raw,
                    file.filename or "answer.wav",
                    vosk_fallback_text=vosk_fallback,
                    initial_prompt=initial_prompt,
                    hotwords=hotwords,
                )
            ),
            200,
        )
    except STTError as exc:
        return api_error(exc.code, exc.message, status=exc.status)


@interview_bp.post("/dev/stt-lab")
def post_dev_stt_lab():
    import os

    if os.getenv("ENABLE_DEV_TOOLS", "0").strip() != "1":
        return api_error("NOT_FOUND", "Dev tools disabled.", status=404)
    file = request.files.get("audio")
    if file is None:
        return api_error("VALIDATION_ERROR", "audio file is required.", status=400)
    engines_raw = request.form.get("engines", "whisper:base.en,vosk")
    engines = [e.strip() for e in engines_raw.split(",") if e.strip()][:6]
    reference = request.form.get("reference_text", "").strip() or None
    try:
        results = transcribe_for_stt_lab(file.read(), engines, reference_text=reference)
        return jsonify({"results": results}), 200
    except STTError as exc:
        return api_error(exc.code, exc.message, status=exc.status)


@interview_bp.post("/answer")
@jwt_required()
def post_answer():
    user_id = get_jwt_identity()
    if not _check_rate_limit(user_id, 30):
        return api_error("RATE_LIMITED", "Rate limit exceeded.", status=429)
    payload = AnswerSchema.model_validate(request.get_json(silent=True) or {})
    try:
        res = submit_answer(
            user_id=user_id,
            db=get_db(),
            session_id=payload.session_id,
            question_id=payload.question_id,
            transcript=payload.transcript,
            skipped=payload.skipped,
            models_dir=current_app.config.get("MODELS_DIR"),
        )
        return jsonify(res), 200
    except InterviewError as exc:
        return api_error(exc.code, exc.message, status=exc.status)


@interview_bp.post("/finish")
@jwt_required()
def post_finish():
    user_id = get_jwt_identity()
    payload = FinishSchema.model_validate(request.get_json(silent=True) or {})
    try:
        return jsonify(finish_interview(user_id, get_db(), payload.session_id)), 200
    except InterviewError as exc:
        return api_error(exc.code, exc.message, status=exc.status)


@interview_bp.get("/sessions")
@jwt_required()
def get_sessions():
    user_id = get_jwt_identity()
    return jsonify({"sessions": list_sessions(user_id, get_db())}), 200


@interview_bp.get("/report/<report_id>")
@jwt_required()
def get_one_report(report_id: str):
    user_id = get_jwt_identity()
    rep = get_report(user_id, get_db(), report_id)
    if rep is None:
        return api_error("REPORT_NOT_FOUND", "Interview report not found.", status=404)
    return jsonify(rep), 200


@interview_bp.delete("/session/<session_id>")
@jwt_required()
def delete_one_session(session_id: str):
    user_id = get_jwt_identity()
    if not delete_session(user_id, get_db(), session_id):
        return api_error("SESSION_NOT_FOUND", "Interview session not found.", 404)
    return jsonify({"deleted": True, "session_id": session_id}), 200


def register_interview_socketio(socketio) -> None:
    """Register /interview Socket.IO namespace with JWT auth and drop-if-busy frame handling."""

    @socketio.on("connect", namespace="/interview")
    def on_connect(auth=None):
        token = None
        if isinstance(auth, dict):
            token = auth.get("token")
        if not token:
            hdr = request.headers.get("Authorization", "")
            if hdr.startswith("Bearer "):
                token = hdr.split("Bearer ", 1)[1].strip()
        if not token:
            return False
        try:
            decoded = decode_token(token)
            uid = str(decoded.get("sub") or "")
            if not uid:
                return False
            _SID_USERS[request.sid] = uid
            return True
        except Exception:
            return False

    @socketio.on("disconnect", namespace="/interview")
    def on_disconnect():
        _SID_USERS.pop(request.sid, None)
        with _BUSY_LOCK:
            _SID_BUSY.discard(request.sid)
        with _AUDIO_LOCK:
            _VOSK_SESSIONS.pop(request.sid, None)
            _AUDIO_BUSY.discard(request.sid)

    @socketio.on("audio_start", namespace="/interview")
    def on_audio_start(data=None):
        sid = request.sid
        if sid not in _SID_USERS:
            return
        sr = int((data or {}).get("sample_rate") or 16000)
        with _AUDIO_LOCK:
            _VOSK_SESSIONS.pop(sid, None)
            try:
                _VOSK_SESSIONS[sid] = LiveVoskSession(sample_rate=sr)
            except Exception:
                pass

    @socketio.on("audio_chunk", namespace="/interview")
    def on_audio_chunk(data):
        sid = request.sid
        if sid not in _SID_USERS:
            return
        with _AUDIO_LOCK:
            if sid in _AUDIO_BUSY:
                return  # drop chunk if server falls behind
            sess = _VOSK_SESSIONS.get(sid)
            if sess is None:
                return
            if time.monotonic() - sess.created_at > 130.0:
                _VOSK_SESSIONS.pop(sid, None)
                return
            _AUDIO_BUSY.add(sid)

        try:
            pcm = data.get("pcm") if isinstance(data, dict) else data
            if isinstance(pcm, (bytes, bytearray)):
                res = sess.accept_chunk(bytes(pcm))
                if res["text"]:
                    emit("caption", {"text": res["text"], "is_final": res["is_final"], "ts": time.time()})
        except Exception:
            pass
        finally:
            with _AUDIO_LOCK:
                _AUDIO_BUSY.discard(sid)

    @socketio.on("audio_end", namespace="/interview")
    def on_audio_end(_data=None):
        sid = request.sid
        with _AUDIO_LOCK:
            sess = _VOSK_SESSIONS.pop(sid, None)
            _AUDIO_BUSY.discard(sid)
        if sess is not None:
            try:
                final_txt = sess.finalize()
                if final_txt:
                    emit("caption", {"text": final_txt, "is_final": True, "ts": time.time()})
            except Exception:
                pass

    @socketio.on("frame", namespace="/interview")
    def on_frame(data):
        sid = request.sid
        uid = _SID_USERS.get(sid)
        if not uid or not isinstance(data, dict):
            return

        # Drop frame immediately if previous frame is still being processed (never queue)
        with _BUSY_LOCK:
            if sid in _SID_BUSY:
                return
            _SID_BUSY.add(sid)

        try:
            session_id = str(data.get("session_id") or "")
            ts = float(data.get("ts") or 0.0)
            raw_jpeg = data.get("jpeg")
            if isinstance(raw_jpeg, (bytes, bytearray)):
                jpeg_bytes = bytes(raw_jpeg)
            elif isinstance(raw_jpeg, str):
                b64 = raw_jpeg.split(",", 1)[1] if "," in raw_jpeg else raw_jpeg
                jpeg_bytes = base64.b64decode(b64)
            else:
                return

            pred = get_emotion_predictor(current_app.config.get("MODELS_DIR")).predict_frame_bytes(jpeg_bytes)
            if pred.get("face") and session_id:
                append_emotion_frame(session_id, uid, get_db(), ts=ts, label=pred["label"], probs=pred["probs"])

            emit("emotion", {"ts": ts, "label": pred["label"], "probs": pred["probs"], "face": pred["face"]})
        except Exception:
            pass
        finally:
            with _BUSY_LOCK:
                _SID_BUSY.discard(sid)

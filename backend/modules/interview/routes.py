"""Mock Interview routes and Socket.IO /interview namespace."""

from __future__ import annotations

from typing import Literal

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from flask_socketio import SocketIO, emit
from pydantic import BaseModel, Field

from modules.interview.service import (
    finish_interview_mock,
    process_frame_mock,
    score_answer_mock,
    start_interview_mock,
)

interview_bp = Blueprint("interview", __name__)


class InterviewStartSchema(BaseModel):
    target_role_soc: str = Field(min_length=1, max_length=30)
    type: Literal["technical", "hr", "mixed"] = "mixed"
    num_questions: int = Field(default=5, ge=1, le=15)


class InterviewAnswerSchema(BaseModel):
    session_id: str = Field(min_length=1, max_length=120)
    question_id: str = Field(min_length=1, max_length=60)
    transcript: str = Field(min_length=1, max_length=10000)


class InterviewFinishSchema(BaseModel):
    session_id: str = Field(min_length=1, max_length=120)


@interview_bp.post("/start")
@jwt_required()
def start_interview():
    payload = InterviewStartSchema.model_validate(request.get_json(silent=True) or {})
    return jsonify(
        start_interview_mock(payload.target_role_soc, payload.type, payload.num_questions)
    ), 200


@interview_bp.post("/answer")
@jwt_required()
def submit_answer():
    payload = InterviewAnswerSchema.model_validate(request.get_json(silent=True) or {})
    return jsonify(
        score_answer_mock(payload.session_id, payload.question_id, payload.transcript)
    ), 200


@interview_bp.post("/finish")
@jwt_required()
def finish_interview():
    payload = InterviewFinishSchema.model_validate(request.get_json(silent=True) or {})
    return jsonify(finish_interview_mock(payload.session_id)), 200


def register_interview_socketio(sio: SocketIO) -> None:
    @sio.on("frame", namespace="/interview")
    def handle_frame(_data):
        # Frame is discarded immediately in memory; never persisted to disk or DB.
        emit("emotion", process_frame_mock(), namespace="/interview")

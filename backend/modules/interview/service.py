"""Mock Interview service (Step 2). Frames are never stored."""

from __future__ import annotations

import time
from typing import Any


def start_interview_mock(target_role_soc: str, interview_type: str, num_questions: int) -> dict[str, Any]:
    _ = (target_role_soc, num_questions)
    category = "hr" if interview_type == "hr" else "technical"
    text = (
        "Tell me about a challenging team project and how you handled disagreements."
        if category == "hr"
        else "Walk me through how you would design a rate-limited REST API for a student portal."
    )
    return {
        "mock": True,
        "session_id": "int_mock_001",
        "question": {
            "id": "q1",
            "text": text,
            "category": category,
        },
    }


def score_answer_mock(session_id: str, question_id: str, transcript: str) -> dict[str, Any]:
    _ = (session_id, transcript)
    next_q = (
        None
        if question_id == "q2"
        else {
            "id": "q2",
            "text": "Tell me about a time you debugged a tricky issue under a tight deadline.",
            "category": "hr",
        }
    )
    return {
        "mock": True,
        "rubric": {
            "correctness": 8,
            "completeness": 7,
            "relevance": 9,
            "clarity": 8,
        },
        "feedback": "Good explanation of core concepts; add concrete metrics or edge cases to strengthen completeness.",
        "next_question": next_q,
    }


def finish_interview_mock(session_id: str) -> dict[str, Any]:
    _ = session_id
    return {
        "mock": True,
        "answer_quality": 80,
        "composure": 84,
        "emotion_summary": {
            "neutral": 68,
            "happy": 20,
            "fear": 6,
            "surprise": 4,
            "sad": 2,
            "angry": 0,
            "disgust": 0,
        },
        "report_id": "rep_mock_001",
    }


def process_frame_mock() -> dict[str, Any]:
    """Return mock emotion probabilities without storing any image frame."""
    return {
        "mock": True,
        "t": round(time.time(), 2),
        "label": "neutral",
        "probs": {
            "angry": 0.02,
            "disgust": 0.01,
            "fear": 0.04,
            "happy": 0.14,
            "sad": 0.03,
            "surprise": 0.04,
            "neutral": 0.72,
        },
    }

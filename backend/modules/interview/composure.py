"""Session composure scoring from 7-class facial emotion probabilities.

NOTE: This formula is a HEURISTIC, NOT VALIDATED. Facial expression is not the same
as nervousness; it will be checked against faculty mock-panel ratings during the pilot.
"""

from __future__ import annotations

from typing import Mapping, Sequence

COMPOSURE_WEIGHTS: dict[str, float] = {
    "happy": 1.0,
    "neutral": 0.9,
    "surprise": 0.5,
    "sad": 0.25,
    "angry": 0.1,
    "disgust": 0.1,
    "fear": 0.0,
}

MIN_FRAMES_FOR_COMPOSURE = 10


def frame_composure(probs: Mapping[str, float]) -> float:
    """Turn one frame's 7 emotion probabilities into a 0-100 composure score."""
    total_prob = sum(max(0.0, float(probs.get(lbl, 0.0))) for lbl in COMPOSURE_WEIGHTS)
    if total_prob <= 0.0:
        return 0.0
    weighted = sum(
        (max(0.0, float(probs.get(lbl, 0.0))) / total_prob) * weight
        for lbl, weight in COMPOSURE_WEIGHTS.items()
    )
    return round(weighted * 100.0, 2)


def session_composure(frames: Sequence[Mapping[str, float]]) -> dict[str, object]:
    """Aggregate per-frame probabilities into session composure (0-100 or None if < 10 frames) and emotion %."""
    if not frames:
        return {
            "composure": None,
            "frame_count": 0,
            "emotion_summary": {lbl: 0.0 for lbl in COMPOSURE_WEIGHTS},
        }

    counts = {lbl: 0 for lbl in COMPOSURE_WEIGHTS}
    for f in frames:
        top_lbl = max(COMPOSURE_WEIGHTS, key=lambda k: float(f.get(k, 0.0)))
        counts[top_lbl] += 1

    n = len(frames)
    emotion_summary = {lbl: round((cnt / n) * 100.0, 2) for lbl, cnt in counts.items()}
    if n < MIN_FRAMES_FOR_COMPOSURE:
        return {
            "composure": None,
            "frame_count": n,
            "emotion_summary": emotion_summary,
        }

    scores = [frame_composure(f) for f in frames]
    return {
        "composure": round(sum(scores) / n, 2),
        "frame_count": n,
        "emotion_summary": emotion_summary,
    }

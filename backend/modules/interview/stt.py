"""Server-side Speech-to-Text using faster-whisper (lazy singleton, immediate temp audio cleanup)."""

from __future__ import annotations

import os
import tempfile
import threading
from pathlib import Path
from typing import Any

MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB

_WHISPER_LOCK = threading.Lock()
_WHISPER_MODEL: Any = None


class STTError(Exception):
    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def _is_valid_audio_magic(raw: bytes, filename: str) -> bool:
    if len(raw) < 12:
        return False
    # WebM / Matroska: 1A 45 DF A3
    if raw[:4] == b"\x1a\x45\xdf\xa3":
        return True
    # OGG: OggS
    if raw[:4] == b"OggS":
        return True
    # MP4 / M4A: ....ftyp
    if raw[4:8] == b"ftyp":
        return True
    # WAV: RIFF....WAVE
    if raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
        return True
    # Fallback check for valid audio extension if magic is offset
    ext = Path(filename or "").suffix.lower()
    return ext in {".webm", ".ogg", ".mp4", ".m4a", ".wav"}


def get_whisper_model():
    global _WHISPER_MODEL
    if _WHISPER_MODEL is None:
        with _WHISPER_LOCK:
            if _WHISPER_MODEL is None:
                from faster_whisper import WhisperModel

                model_size = os.getenv("WHISPER_MODEL", "base").strip() or "base"
                compute_type = os.getenv("WHISPER_COMPUTE", "int8").strip() or "int8"
                _WHISPER_MODEL = WhisperModel(model_size, device="cpu", compute_type=compute_type)
    return _WHISPER_MODEL


def transcribe_audio_bytes(raw_bytes: bytes, filename: str = "answer.webm") -> dict[str, Any]:
    """Transcribe audio bytes and guarantee immediate deletion of temp file (even on errors)."""
    if not raw_bytes:
        raise STTError("EMPTY_AUDIO", "Audio file is empty.", 400)
    if len(raw_bytes) > MAX_AUDIO_BYTES:
        raise STTError("FILE_TOO_LARGE", "Audio file exceeds 10 MB limit.", 400)
    if not _is_valid_audio_magic(raw_bytes, filename):
        raise STTError("UNSUPPORTED_AUDIO", "Unsupported audio format. Use WebM, OGG, MP4, or WAV.", 400)

    ext = Path(filename or "answer.webm").suffix.lower() or ".webm"
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            tmp.write(raw_bytes)
            tmp_path = tmp.name

        model = get_whisper_model()
        segments, info = model.transcribe(tmp_path, language="en", vad_filter=True)
        seg_list = list(segments)
        text = " ".join(s.text.strip() for s in seg_list if s.text and s.text.strip()).strip()
        duration_s = round(float(getattr(info, "duration", 0.0) or 0.0), 2)
        max_dur = float(os.getenv("MAX_ANSWER_SECONDS", "120") or "120")
        if duration_s > max_dur + 5.0:
            raise STTError("AUDIO_TOO_LONG", f"Answer exceeds {int(max_dur)}s maximum duration.", 400)
        if not text:
            raise STTError("NO_SPEECH", "No speech detected in audio. Please try recording again.", 422)

        avg_logprob = (
            sum(float(getattr(s, "avg_logprob", -0.5)) for s in seg_list) / len(seg_list)
            if seg_list
            else -1.0
        )
        conf = round(max(0.0, min(1.0, 1.0 + (avg_logprob / 2.0))), 2)
        return {"transcript": text, "duration_s": duration_s, "stt_confidence": conf}
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

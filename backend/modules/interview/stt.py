"""Server-side Speech-to-Text: Whisper (final) + Vosk (live captions & fallback)."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import wave
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from pathlib import Path
from typing import Any

MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB
WHISPER_TIMEOUT_SEC = 60.0

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_WHISPER_LOCK = threading.Lock()
_VOSK_LOCK = threading.Lock()
_WARMUP_LOCK = threading.Lock()

_WHISPER_MODEL: Any = None
_VOSK_MODEL: Any = None
_WARMUP_STATE: dict[str, Any] = {
    "status": "idle",  # idle | loading | ready | error
    "whisper": "idle",
    "vosk": "idle",
    "error": None,
}
_STT_EXECUTOR = ThreadPoolExecutor(max_workers=2)


class STTError(Exception):
    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def _resolve_dir(env_key: str, default_rel: str) -> Path:
    raw = os.getenv(env_key, "").strip() or default_rel
    p = Path(raw)
    if not p.is_absolute():
        p = (_BACKEND_ROOT / p).resolve()
    return p


def _is_valid_audio_magic(raw: bytes, filename: str) -> bool:
    if len(raw) < 12:
        return False
    if raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
        return True
    if raw[:4] == b"\x1a\x45\xdf\xa3":
        return True
    if raw[:4] == b"OggS":
        return True
    if raw[4:8] == b"ftyp":
        return True
    ext = Path(filename or "").suffix.lower()
    return ext in {".wav", ".webm", ".ogg", ".mp4", ".m4a"}


def get_whisper_model():
    global _WHISPER_MODEL
    if _WHISPER_MODEL is None:
        with _WHISPER_LOCK:
            if _WHISPER_MODEL is None:
                from faster_whisper import WhisperModel

                local_dir = _resolve_dir("WHISPER_MODEL_DIR", "../resources/models/whisper-base")
                model_ref = str(local_dir) if (local_dir / "model.bin").exists() else (os.getenv("WHISPER_MODEL", "base").strip() or "base")
                compute_type = os.getenv("WHISPER_COMPUTE", "int8").strip() or "int8"
                _WHISPER_MODEL = WhisperModel(model_ref, device="cpu", compute_type=compute_type)
    return _WHISPER_MODEL


def get_vosk_model():
    global _VOSK_MODEL
    if _VOSK_MODEL is None:
        with _VOSK_LOCK:
            if _VOSK_MODEL is None:
                vosk_dir = _resolve_dir("VOSK_MODEL_DIR", "../resources/models/vosk")
                if not ((vosk_dir / "am").exists() or (vosk_dir / "conf").exists()):
                    return None
                from vosk import Model, SetLogLevel

                SetLogLevel(-1)
                _VOSK_MODEL = Model(str(vosk_dir))
    return _VOSK_MODEL


def start_warmup() -> dict[str, Any]:
    """Start background warm-up of Whisper + Vosk and return current status immediately."""
    with _WARMUP_LOCK:
        if _WARMUP_STATE["status"] in {"loading", "ready"}:
            return dict(_WARMUP_STATE)
        _WARMUP_STATE.update({"status": "loading", "whisper": "loading", "vosk": "loading", "error": None})

    def _run():
        err_msgs: list[str] = []
        try:
            get_whisper_model()
            _WARMUP_STATE["whisper"] = "ready"
        except Exception as exc:
            _WARMUP_STATE["whisper"] = "error"
            err_msgs.append(f"Whisper: {exc}")

        try:
            vm = get_vosk_model()
            _WARMUP_STATE["vosk"] = "ready" if vm is not None else "missing"
        except Exception as exc:
            _WARMUP_STATE["vosk"] = "error"
            err_msgs.append(f"Vosk: {exc}")

        if _WARMUP_STATE["whisper"] == "ready" or _WARMUP_STATE["vosk"] == "ready":
            _WARMUP_STATE["status"] = "ready"
        else:
            _WARMUP_STATE["status"] = "error"
        _WARMUP_STATE["error"] = "; ".join(err_msgs) if err_msgs else None

    threading.Thread(target=_run, daemon=True).start()
    return dict(_WARMUP_STATE)


def get_warmup_status() -> dict[str, Any]:
    return dict(_WARMUP_STATE)


class LiveVoskSession:
    """In-memory Vosk KaldiRecognizer for one active spoken answer."""

    def __init__(self, sample_rate: int = 16000) -> None:
        from vosk import KaldiRecognizer

        model = get_vosk_model()
        if model is None:
            raise RuntimeError("Vosk model not installed.")
        self.sample_rate = int(sample_rate or 16000)
        self.rec = KaldiRecognizer(model, self.sample_rate)
        self.created_at = time.monotonic()
        self.finals: list[str] = []

    def accept_chunk(self, pcm_bytes: bytes) -> dict[str, Any]:
        if not pcm_bytes:
            return {"text": "", "is_final": False}
        if self.rec.AcceptWaveform(pcm_bytes):
            res = json.loads(self.rec.Result() or "{}")
            txt = (res.get("text") or "").strip()
            if txt:
                self.finals.append(txt)
            return {"text": " ".join(self.finals).strip(), "is_final": True}
        part = json.loads(self.rec.PartialResult() or "{}")
        ptxt = (part.get("partial") or "").strip()
        full = (" ".join(self.finals) + " " + ptxt).strip()
        return {"text": full, "is_final": False}

    def finalize(self) -> str:
        res = json.loads(self.rec.FinalResult() or "{}")
        txt = (res.get("text") or "").strip()
        if txt:
            self.finals.append(txt)
        return " ".join(self.finals).strip()


def _transcribe_wav_with_vosk(wav_path: str) -> str:
    model = get_vosk_model()
    if model is None:
        return ""
    from vosk import KaldiRecognizer

    with wave.open(wav_path, "rb") as wf:
        rec = KaldiRecognizer(model, wf.getframerate())
        parts: list[str] = []
        while True:
            data = wf.readframes(4000)
            if not data:
                break
            if rec.AcceptWaveform(data):
                txt = (json.loads(rec.Result() or "{}").get("text") or "").strip()
                if txt:
                    parts.append(txt)
        ftxt = (json.loads(rec.FinalResult() or "{}").get("text") or "").strip()
        if ftxt:
            parts.append(ftxt)
        return " ".join(parts).strip()


def _run_whisper_sync(tmp_path: str) -> dict[str, Any]:
    import numpy as np

    model = get_whisper_model()
    audio_input: Any = tmp_path
    if tmp_path.lower().endswith(".wav"):
        with wave.open(tmp_path, "rb") as wf:
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            sr = wf.getframerate()
            raw = wf.readframes(wf.getnframes())
        if sw == 2:
            arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        else:
            arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
        if ch > 1:
            arr = arr.reshape(-1, ch).mean(axis=1)
        if sr != 16000 and len(arr) > 0:
            n_out = int(round(len(arr) * 16000 / sr))
            arr = np.interp(np.linspace(0, len(arr) - 1, n_out), np.arange(len(arr)), arr).astype(np.float32)
        audio_input = arr

    segments, info = model.transcribe(audio_input, language="en", vad_filter=True)
    seg_list = list(segments)
    text = " ".join(s.text.strip() for s in seg_list if s.text and s.text.strip()).strip()
    duration_s = round(float(getattr(info, "duration", 0.0) or 0.0), 2)
    avg_logprob = (
        sum(float(getattr(s, "avg_logprob", -0.5)) for s in seg_list) / len(seg_list)
        if seg_list
        else -1.0
    )
    conf = round(max(0.0, min(1.0, 1.0 + (avg_logprob / 2.0))), 2)
    return {"transcript": text, "duration_s": duration_s, "stt_confidence": conf, "stt_engine": "whisper"}


def transcribe_audio_bytes(
    raw_bytes: bytes,
    filename: str = "answer.wav",
    vosk_fallback_text: str | None = None,
) -> dict[str, Any]:
    """Transcribe audio with Whisper (25s timeout) and fall back to Vosk if Whisper fails/times out."""
    if not raw_bytes:
        raise STTError("EMPTY_AUDIO", "Audio file is empty.", 400)
    if len(raw_bytes) > MAX_AUDIO_BYTES:
        raise STTError("FILE_TOO_LARGE", "Audio file exceeds 10 MB limit.", 400)
    if not _is_valid_audio_magic(raw_bytes, filename):
        raise STTError("UNSUPPORTED_AUDIO", "Unsupported audio format. Use WAV, WebM, OGG, or MP4.", 400)

    ext = Path(filename or "answer.wav").suffix.lower() or ".wav"
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            tmp.write(raw_bytes)
            tmp_path = tmp.name

        try:
            fut = _STT_EXECUTOR.submit(_run_whisper_sync, tmp_path)
            res = fut.result(timeout=WHISPER_TIMEOUT_SEC)
            max_dur = float(os.getenv("MAX_ANSWER_SECONDS", "120") or "120")
            if res["duration_s"] > max_dur + 5.0:
                raise STTError("AUDIO_TOO_LONG", f"Answer exceeds {int(max_dur)}s maximum duration.", 400)
            if res["transcript"]:
                return res
        except STTError:
            raise
        except (FuturesTimeoutError, Exception):
            # Fall through to Vosk fallback below
            pass

        # Fallback to Vosk (live text or WAV decode)
        fb_text = (vosk_fallback_text or "").strip()
        if not fb_text and ext == ".wav":
            try:
                fb_text = _transcribe_wav_with_vosk(tmp_path)
            except Exception:
                fb_text = ""

        if fb_text:
            return {
                "transcript": fb_text,
                "duration_s": 0.0,
                "stt_confidence": 0.7,
                "stt_engine": "vosk",
                "notice": "Used offline Vosk transcript because Whisper was unavailable or timed out.",
            }

        raise STTError("NO_SPEECH", "We could not hear that. Type your answer or record again.", 422)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

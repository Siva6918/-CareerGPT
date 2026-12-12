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
WHISPER_TIMEOUT_SEC = float(os.getenv("WHISPER_TIMEOUT_SEC", "45") or "45")

_JUNK_HALLUCINATIONS = {
    "thank you",
    "thank you.",
    "thanks for watching",
    "thanks for watching.",
    "thank you for watching",
    "thank you for watching.",
    "subscribe",
    "you",
    "bye",
    "bye.",
    "subtitles by",
}

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_WHISPER_LOCK = threading.Lock()
_WHISPER_INFER_LOCK = threading.Lock()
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


def resolve_whisper_model_ref() -> str:
    """Prefer local whisper-base.en (default), falling back to local whisper-base or WHISPER_MODEL."""
    env_dir = os.getenv("WHISPER_MODEL_DIR", "").strip()
    if env_dir:
        p = _resolve_dir("WHISPER_MODEL_DIR", "../resources/models/whisper-base.en")
        if (p / "model.bin").exists():
            return str(p)
    base_en_dir = _resolve_dir("WHISPER_MODEL_DIR", "../resources/models/whisper-base.en")
    if (base_en_dir / "model.bin").exists():
        return str(base_en_dir)
    base_dir = (_BACKEND_ROOT / "../resources/models/whisper-base").resolve()
    if (base_dir / "model.bin").exists():
        return str(base_dir)
    return os.getenv("WHISPER_MODEL", "base.en").strip() or "base.en"


def get_whisper_model():
    global _WHISPER_MODEL
    if _WHISPER_MODEL is None:
        with _WHISPER_LOCK:
            if _WHISPER_MODEL is None:
                from faster_whisper import WhisperModel

                model_ref = resolve_whisper_model_ref()
                compute_type = os.getenv("WHISPER_COMPUTE", "int8").strip() or "int8"
                phys_cores = min(4, max(2, (os.cpu_count() or 4) // 2))
                try:
                    _WHISPER_MODEL = WhisperModel(
                        model_ref,
                        device="cpu",
                        compute_type=compute_type,
                        cpu_threads=phys_cores,
                        num_workers=1,
                    )
                except Exception:
                    fallback_dir = (_BACKEND_ROOT / "../resources/models/whisper-base").resolve()
                    fb_ref = str(fallback_dir) if (fallback_dir / "model.bin").exists() else "base"
                    _WHISPER_MODEL = WhisperModel(
                        fb_ref,
                        device="cpu",
                        compute_type=compute_type,
                        cpu_threads=phys_cores,
                        num_workers=1,
                    )
    return _WHISPER_MODEL


def _has_vosk_files(p: Path) -> bool:
    return p.is_dir() and (p / "am").is_dir() and (p / "conf").is_dir() and (p / "graph").is_dir()


def resolve_vosk_model_dir() -> Path:
    """Resolve Vosk model directory from VOSK_MODEL_DIR, descending into nested or sibling vosk-model* dirs."""
    vosk_dir = _resolve_dir("VOSK_MODEL_DIR", "../resources/models/vosk")
    if _has_vosk_files(vosk_dir):
        return vosk_dir

    # Single nested model directory inside vosk_dir
    if vosk_dir.is_dir():
        subdirs = [d for d in vosk_dir.iterdir() if d.is_dir()]
        if len(subdirs) == 1 and _has_vosk_files(subdirs[0]):
            return subdirs[0]
        for d in subdirs:
            if _has_vosk_files(d):
                return d

    # Parent directory (e.g. resources/models/vosk-model-small-en-in-0.4)
    parent = vosk_dir.parent
    if parent.is_dir():
        for d in sorted(parent.iterdir()):
            if d.is_dir() and d.name.startswith("vosk-model") and _has_vosk_files(d):
                return d

    raise FileNotFoundError(
        f"Valid Vosk model (requiring am/, conf/, graph/) not found at {vosk_dir} or {parent}."
    )


def get_vosk_model():
    global _VOSK_MODEL
    if _VOSK_MODEL is None:
        with _VOSK_LOCK:
            if _VOSK_MODEL is None:
                try:
                    vosk_dir = resolve_vosk_model_dir()
                except FileNotFoundError:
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

        try:
            from modules.interview.emotion import get_emotion_predictor

            get_emotion_predictor()
        except Exception:
            pass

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


def _is_hallucination_segment(text: str, no_speech_prob: float, avg_logprob: float, audio_rms: float) -> bool:
    clean = " ".join((text or "").lower().strip().split())
    if not clean:
        return True
    if clean in _JUNK_HALLUCINATIONS and (no_speech_prob > 0.45 or avg_logprob < -0.9 or audio_rms < 0.004):
        return True
    if no_speech_prob > 0.85 and avg_logprob < -1.1:
        return True
    return False


def _whisper_engine_label() -> str:
    ref = resolve_whisper_model_ref()
    name = Path(ref).name.replace("whisper-", "") if ("/" in ref or "\\" in ref) else ref
    return f"Whisper {name}"


def _run_whisper_sync(
    tmp_path: str,
    *,
    initial_prompt: str | None = None,
    hotwords: str | None = None,
    model_override: Any = None,
    engine_label: str | None = None,
) -> dict[str, Any]:
    import numpy as np

    model = model_override or get_whisper_model()
    audio_input: Any = tmp_path
    audio_rms = 0.05
    if tmp_path.lower().endswith(".wav"):
        with wave.open(tmp_path, "rb") as wf:
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            sr = wf.getframerate()
            raw = wf.readframes(wf.getnframes())
        if sr != 16000 or ch != 1:
            raise STTError("INVALID_SAMPLE_RATE", f"WAV audio must be 16000 Hz mono (got {sr} Hz, {ch} ch).", 400)
        if sw == 2:
            arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        else:
            arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
        if len(arr) > 0:
            audio_rms = float(np.sqrt(np.mean(np.square(arr))))
        audio_input = arr

    transcribe_kwargs: dict[str, Any] = {
        "language": "en",
        "beam_size": 1,
        "condition_on_previous_text": False,
        "vad_filter": True,
        "vad_parameters": {"min_silence_duration_ms": 600},
    }
    if initial_prompt:
        transcribe_kwargs["initial_prompt"] = initial_prompt[:240]
    if hotwords:
        transcribe_kwargs["hotwords"] = hotwords[:200]

    with _WHISPER_INFER_LOCK:
        try:
            segments, info = model.transcribe(audio_input, **transcribe_kwargs)
            seg_list = list(segments)
        except Exception:
            # Retry without VAD or hotwords if Silero/kwargs unsupported
            transcribe_kwargs["vad_filter"] = False
            transcribe_kwargs.pop("vad_parameters", None)
            transcribe_kwargs.pop("hotwords", None)
            segments, info = model.transcribe(audio_input, **transcribe_kwargs)
            seg_list = list(segments)

    kept_segs = [
        s
        for s in seg_list
        if not _is_hallucination_segment(
            getattr(s, "text", ""),
            float(getattr(s, "no_speech_prob", 0.0) or 0.0),
            float(getattr(s, "avg_logprob", -0.5) or -0.5),
            audio_rms,
        )
    ]
    text = " ".join(s.text.strip() for s in kept_segs if s.text and s.text.strip()).strip()
    duration_s = round(float(getattr(info, "duration", 0.0) or 0.0), 2)
    avg_logprob = (
        sum(float(getattr(s, "avg_logprob", -0.5)) for s in kept_segs) / len(kept_segs)
        if kept_segs
        else -1.0
    )
    conf = round(max(0.0, min(1.0, 1.0 + (avg_logprob / 2.0))), 2)
    return {
        "transcript": text,
        "duration_s": duration_s,
        "stt_confidence": conf,
        "stt_engine": "whisper",
        "stt_engine_label": engine_label or _whisper_engine_label(),
        "low_confidence_transcript": conf < 0.45,
    }


def _run_groq_whisper(tmp_path: str, prompt: str | None = None) -> dict[str, Any]:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not set.")
    from groq import Groq

    client = Groq(api_key=api_key, timeout=30.0)
    with open(tmp_path, "rb") as f:
        resp = client.audio.transcriptions.create(
            file=(Path(tmp_path).name, f.read()),
            model=os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo"),
            language="en",
            prompt=(prompt or "")[:240] or None,
        )
    text = (getattr(resp, "text", "") or "").strip()
    return {
        "transcript": text,
        "duration_s": 0.0,
        "stt_confidence": 0.9,
        "stt_engine": "groq_whisper",
        "stt_engine_label": "Groq Whisper (whisper-large-v3-turbo)",
        "low_confidence_transcript": False,
    }


def transcribe_audio_bytes(
    raw_bytes: bytes,
    filename: str = "answer.wav",
    vosk_fallback_text: str | None = None,
    *,
    initial_prompt: str | None = None,
    hotwords: str | None = None,
) -> dict[str, Any]:
    """Transcribe audio with Whisper (up to 45s timeout), optionally Groq Whisper, or Vosk backup."""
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

        if ext == ".wav":
            try:
                with wave.open(tmp_path, "rb") as wf:
                    sr = wf.getframerate()
                    ch = wf.getnchannels()
                if sr != 16000 or ch != 1:
                    raise STTError("INVALID_SAMPLE_RATE", f"WAV audio must be 16000 Hz mono (got {sr} Hz, {ch} ch).", 400)
            except STTError:
                raise
            except Exception as exc:
                raise STTError("UNSUPPORTED_AUDIO", f"Invalid WAV file: {exc}", 400) from exc

        stt_provider = os.getenv("STT_PROVIDER", "local").strip().lower()
        if stt_provider == "groq" and os.getenv("GROQ_API_KEY", "").strip():
            try:
                res = _run_groq_whisper(tmp_path, prompt=initial_prompt)
                if res["transcript"]:
                    return res
            except Exception:
                pass

        try:
            fut = _STT_EXECUTOR.submit(
                _run_whisper_sync,
                tmp_path,
                initial_prompt=initial_prompt,
                hotwords=hotwords,
            )
            res = fut.result(timeout=WHISPER_TIMEOUT_SEC)
            max_dur = float(os.getenv("MAX_ANSWER_SECONDS", "120") or "120")
            if res["duration_s"] > max_dur + 5.0:
                raise STTError("AUDIO_TOO_LONG", f"Answer exceeds {int(max_dur)}s maximum duration.", 400)
            if res["transcript"]:
                return res
        except STTError:
            raise
        except (FuturesTimeoutError, Exception):
            # Fall through to Vosk backup below (explicitly flagged low_confidence_transcript)
            pass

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
                "stt_confidence": 0.4,
                "stt_engine": "vosk",
                "stt_engine_label": "Vosk (backup, less accurate)",
                "low_confidence_transcript": True,
                "notice": "Used offline Vosk backup because Whisper was unavailable or timed out. Please review/edit before submitting.",
            }

        raise STTError("NO_SPEECH", "We could not hear that. Type your answer or record again.", 422)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def transcribe_for_stt_lab(
    raw_bytes: bytes,
    engines: list[str],
    reference_text: str | None = None,
) -> list[dict[str, Any]]:
    """Run multiple STT engines side-by-side for /dev/stt-lab and delete audio immediately."""
    if not raw_bytes:
        raise STTError("EMPTY_AUDIO", "Audio file is empty.", 400)
    tmp_path: str | None = None
    results: list[dict[str, Any]] = []
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
            tmp.write(raw_bytes)
            tmp_path = tmp.name

        with wave.open(tmp_path, "rb") as wf:
            sr = wf.getframerate()
            ch = wf.getnchannels()
        if sr != 16000 or ch != 1:
            raise STTError("INVALID_SAMPLE_RATE", f"WAV audio must be 16000 Hz mono (got {sr} Hz, {ch} ch).", 400)

        from faster_whisper import WhisperModel
        import jiwer

        ref = (reference_text or "").strip()
        for eng in engines:
            t0 = time.perf_counter()
            try:
                if eng == "vosk":
                    txt = _transcribe_wav_with_vosk(tmp_path)
                elif eng == "groq":
                    txt = _run_groq_whisper(tmp_path)["transcript"]
                elif eng.startswith("whisper:"):
                    mname = eng.split(":", 1)[1].strip() or "base.en"
                    local_dir = (_BACKEND_ROOT / f"../resources/models/whisper-{mname}").resolve()
                    ref_arg = str(local_dir) if (local_dir / "model.bin").exists() else mname
                    mdl = get_whisper_model() if mname == "base.en" else WhisperModel(
                        ref_arg,
                        device="cpu",
                        compute_type=os.getenv("WHISPER_COMPUTE", "int8"),
                        cpu_threads=max(1, min(4, os.cpu_count() or 2)),
                    )
                    txt = _run_whisper_sync(tmp_path, model_override=mdl, engine_label=f"Whisper {mname}")["transcript"]
                else:
                    raise ValueError(f"Unknown engine: {eng}")
                ms = round((time.perf_counter() - t0) * 1000.0, 1)
                wer_val = round(float(jiwer.wer(ref.lower(), txt.lower())), 3) if ref else None
                results.append({"engine": eng, "transcript": txt, "time_ms": ms, "wer": wer_val, "error": None})
            except Exception as exc:
                ms = round((time.perf_counter() - t0) * 1000.0, 1)
                results.append({"engine": eng, "transcript": "", "time_ms": ms, "wer": None, "error": str(exc)})
        return results
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

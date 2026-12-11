"""Self-test for Whisper/Vosk STT using a repeatable 16 kHz mono speech fixture."""

from __future__ import annotations

import os
import sys
import time
import wave
from pathlib import Path

import numpy as np

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from modules.interview.stt import (
    _resolve_dir,
    _transcribe_wav_with_vosk,
    get_vosk_model,
    get_whisper_model,
    resolve_vosk_model_dir,
    transcribe_audio_bytes,
)

FIXTURE_PATH = BACKEND_ROOT / "tests" / "fixtures" / "sample_speech.wav"
EXPECTED_TEXT = "Python and React are used to build full stack web applications with REST APIs."
EXPECTED_KEYWORDS = ("python", "react", "web")


def _resample_wav_to_16k_mono(src: Path, dst: Path) -> None:
    with wave.open(str(src), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    dtype = np.int16 if sw == 2 else np.uint8
    arr = np.frombuffer(raw, dtype=dtype).astype(np.float32)
    if ch > 1:
        arr = arr.reshape(-1, ch).mean(axis=1)
    if sr != 16000 and len(arr) > 0:
        n_out = int(round(len(arr) * 16000 / sr))
        arr = np.interp(np.linspace(0, len(arr) - 1, n_out), np.arange(len(arr)), arr)
    pcm = np.clip(arr, -32768, 32767).astype(np.int16)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dst), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16000)
        out.writeframes(pcm.tobytes())


def ensure_fixture() -> Path:
    if FIXTURE_PATH.exists() and FIXTURE_PATH.stat().st_size > 4000:
        return FIXTURE_PATH
    import pyttsx3

    raw_tmp = FIXTURE_PATH.with_suffix(".raw.wav")
    raw_tmp.parent.mkdir(parents=True, exist_ok=True)
    eng = pyttsx3.init()
    eng.setProperty("rate", 155)
    eng.save_to_file(EXPECTED_TEXT, str(raw_tmp))
    eng.runAndWait()
    _resample_wav_to_16k_mono(raw_tmp, FIXTURE_PATH)
    raw_tmp.unlink(missing_ok=True)
    return FIXTURE_PATH


def main() -> None:
    get_whisper_model()
    wav_path = ensure_fixture()
    raw = wav_path.read_bytes()
    t0 = time.perf_counter()
    res = transcribe_audio_bytes(raw, wav_path.name)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    model_dir = _resolve_dir("WHISPER_MODEL_DIR", "../resources/models/whisper-base")
    print(f"Transcript: {res['transcript']}")
    print(f"Engine: {res['stt_engine']} | Time: {elapsed_ms} ms | Model path: {model_dir}")
    low = res["transcript"].lower()
    missing = [kw for kw in EXPECTED_KEYWORDS if kw not in low]
    if missing:
        raise AssertionError(f"Missing expected keywords {missing} in transcript: {res['transcript']}")

    vosk_dir = resolve_vosk_model_dir()
    assert get_vosk_model() is not None, f"Vosk failed to load from {vosk_dir}"
    tv0 = time.perf_counter()
    vosk_text = _transcribe_wav_with_vosk(str(wav_path))
    vosk_ms = round((time.perf_counter() - tv0) * 1000.0, 1)
    print(f"Vosk Transcript: {vosk_text}")
    print(f"Vosk Time: {vosk_ms} ms | Model path: {vosk_dir}")
    if not any(kw in vosk_text.lower() for kw in EXPECTED_KEYWORDS):
        raise AssertionError(f"Vosk transcript missing expected keywords: {vosk_text}")

    print("stt_selftest PASSED")

    if "--bench" in sys.argv:
        import io

        with wave.open(str(wav_path), "rb") as wf:
            arr = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        for sec in (30, 60):
            reps = max(1, int(sec * 16000 / len(arr)))
            buf = np.tile(arr, reps)[: sec * 16000]
            b = io.BytesIO()
            with wave.open(b, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(16000)
                w.writeframes(buf.tobytes())
            tb = time.perf_counter()
            rb = transcribe_audio_bytes(b.getvalue(), f"bench_{sec}s.wav")
            print(f"Bench {sec}s -> {round((time.perf_counter() - tb) * 1000, 1)} ms | words={len(rb['transcript'].split())}")

    if "--bench" in sys.argv:
        import io

        with wave.open(str(wav_path), "rb") as wf:
            arr = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        for sec in (30, 60):
            reps = int(sec * 16000 / len(arr)) + 1
            buf = np.tile(arr, reps)[: sec * 16000]
            bio = io.BytesIO()
            with wave.open(bio, "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(16000)
                out.writeframes(buf.tobytes())
            t0 = time.perf_counter()
            transcribe_audio_bytes(bio.getvalue(), f"bench_{sec}s.wav")
            print(f"{sec}s Whisper base time: {round((time.perf_counter() - t0) * 1000, 1)} ms")


if __name__ == "__main__":
    main()

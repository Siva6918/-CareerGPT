"""Benchmark Whisper speed and WER across models and decoding flags on 30s and 60s speech."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import wave
from pathlib import Path

import jiwer
import numpy as np
from faster_whisper import WhisperModel

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from scripts.stt_selftest import _resample_wav_to_16k_mono

BASE_SENTENCES = (
    "In our final year project we built CareerGPT using React on the frontend and Flask with MongoDB on the backend. "
    "We trained an emotion classifier and indexed over seven thousand software job postings using Sentence BERT and FAISS. "
    "The mock interview module transcribes spoken answers with Whisper and evaluates completeness, clarity, relevance, and correctness. "
    "Students receive a four week roadmap to close their core skill gaps before campus placements."
)


def _make_tts_wav(repeat: int, out_wav: Path) -> str:
    import pyttsx3

    text = " ".join([BASE_SENTENCES] * repeat)
    raw_tmp = out_wav.with_suffix(".raw.wav")
    eng = pyttsx3.init()
    eng.setProperty("rate", 155)
    eng.save_to_file(text, str(raw_tmp))
    eng.runAndWait()
    _resample_wav_to_16k_mono(raw_tmp, out_wav)
    raw_tmp.unlink(missing_ok=True)
    return text


def _load_pcm_float(wav_path: Path) -> tuple[np.ndarray, float]:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return arr, round(n_frames / float(sr), 2)


def main() -> None:
    phys_cores = max(2, (os.cpu_count() or 4) // 2)
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        wav30 = td_path / "ref30.wav"
        wav60 = td_path / "ref60.wav"
        ref30_txt = _make_tts_wav(1, wav30)
        ref60_txt = _make_tts_wav(2, wav60)
        arr30, dur30 = _load_pcm_float(wav30)
        arr60, dur60 = _load_pcm_float(wav60)
        print(f"Fixtures: 30s-class={dur30}s, 60s-class={dur60}s, cpu_count={os.cpu_count()}, cpu_threads={phys_cores}")

        local_base = REPO_ROOT / "resources" / "models" / "whisper-base"
        base_ref = str(local_base) if (local_base / "model.bin").exists() else "base"

        configs = [
            ("base (default beam=5, vad=True)", base_ref, 5, True, True, 0),
            ("base (beam=1, no_prev, cores, vad=True)", base_ref, 1, False, True, phys_cores),
            ("base (beam=1, no_prev, cores, vad=False)", base_ref, 1, False, False, phys_cores),
            ("base.en (beam=1, no_prev, cores, vad=True)", "base.en", 1, False, True, phys_cores),
            ("tiny.en (beam=1, no_prev, cores, vad=True)", "tiny.en", 1, False, True, phys_cores),
        ]

        rows = []
        for label, mref, beam, cond_prev, vad, threads in configs:
            if mref in {"base.en", "tiny.en"}:
                from huggingface_hub import snapshot_download

                dl_dir = td_path / mref
                snapshot_download(
                    repo_id=f"Systran/faster-whisper-{mref}",
                    local_dir=str(dl_dir),
                )
                mref = str(dl_dir)
            model = WhisperModel(mref, device="cpu", compute_type="int8", cpu_threads=threads, num_workers=1)
            for tag, arr, ref_txt, dur in [("30s", arr30, ref30_txt, dur30), ("60s", arr60, ref60_txt, dur60)]:
                t0 = time.perf_counter()
                segs, _ = model.transcribe(
                    arr,
                    language="en",
                    beam_size=beam,
                    condition_on_previous_text=cond_prev,
                    vad_filter=vad,
                )
                hyp = " ".join(s.text.strip() for s in segs if s.text).strip()
                dt = round(time.perf_counter() - t0, 2)
                wer = round(jiwer.wer(ref_txt.lower(), hyp.lower()), 3)
                rows.append((label, tag, dur, dt, wer))
                print(f"  {label:42s} | {tag} ({dur}s) | {dt:5.2f}s | WER={wer:.3f}")


if __name__ == "__main__":
    main()

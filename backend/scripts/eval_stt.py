"""Evaluate faster-whisper WER against a CSV of recorded answers (audio_path, reference_text)."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from jiwer import wer

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from modules.interview.stt import transcribe_audio_bytes


def main() -> None:
    manifest = REPO_ROOT / "docs" / "results" / "stt_eval_manifest.csv"
    if not manifest.exists():
        pd.DataFrame([
            {"audio_path": "path/to/answer1.webm", "reference_text": "Type the exact spoken transcript here"}
        ]).to_csv(manifest, index=False)
        print(f"Created template manifest at {manifest}. Record 10 short answers, fill paths + text, and re-run.")
        return

    df = pd.read_csv(manifest)
    refs, hyps = [], []
    for _, row in df.iterrows():
        ap = Path(str(row["audio_path"]))
        if not ap.exists():
            continue
        res = transcribe_audio_bytes(ap.read_bytes(), ap.name)
        refs.append(str(row["reference_text"]))
        hyps.append(res["transcript"])

    if not refs:
        print("No valid audio files found in stt_eval_manifest.csv.")
        return
    score = wer(refs, hyps)
    print(f"Evaluated {len(refs)} recordings -> WER = {score:.4f}")


if __name__ == "__main__":
    main()

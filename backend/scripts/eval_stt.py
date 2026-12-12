"""Evaluate STT engines (Whisper variants + Vosk) on a directory of 16 kHz WAV + .txt reference pairs.

Usage:
  python scripts/eval_stt.py --dir ../resources/stt_eval --engines whisper:base.en,whisper:tiny.en,vosk
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from modules.interview.stt import transcribe_for_stt_lab


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate STT WER and latency across engines.")
    parser.add_argument("--dir", required=True, help="Directory containing *.wav and matching *.txt files")
    parser.add_argument(
        "--engines",
        default="whisper:base.en,whisper:tiny.en,vosk",
        help="Comma-separated engine list",
    )
    args = parser.parse_args()

    folder = Path(args.dir)
    if not folder.is_dir():
        print(f"Directory not found: {folder}", file=sys.stderr)
        return 1

    engines = [e.strip() for e in args.engines.split(",") if e.strip()]
    wavs = sorted(folder.glob("*.wav"))
    if not wavs:
        print(f"No .wav files found in {folder}", file=sys.stderr)
        return 1

    totals: dict[str, dict[str, list[float]]] = {e: {"wer": [], "ms": []} for e in engines}
    print(f"Evaluating {len(wavs)} file(s) across {engines}\n")

    for wav_path in wavs:
        txt_path = wav_path.with_suffix(".txt")
        ref = txt_path.read_text(encoding="utf-8").strip() if txt_path.exists() else ""
        res = transcribe_for_stt_lab(wav_path.read_bytes(), engines, reference_text=ref or None)
        print(f"File: {wav_path.name}")
        for r in res:
            eng = r["engine"]
            if r["error"]:
                print(f"  {eng:16s} | ERROR: {r['error']}")
                continue
            totals[eng]["ms"].append(r["time_ms"])
            if r["wer"] is not None:
                totals[eng]["wer"].append(r["wer"])
            wer_str = f"{r['wer']:.3f}" if r["wer"] is not None else "n/a"
            print(f"  {eng:16s} | {r['time_ms']:7.1f} ms | WER={wer_str} | {r['transcript'][:70]}")

    print("\n--- Summary ---")
    for eng, vals in totals.items():
        avg_ms = sum(vals["ms"]) / len(vals["ms"]) if vals["ms"] else 0.0
        avg_wer = sum(vals["wer"]) / len(vals["wer"]) if vals["wer"] else None
        wer_s = f"{avg_wer:.3f}" if avg_wer is not None else "n/a"
        print(f"{eng:16s} | mean_time={avg_ms:7.1f} ms | mean_WER={wer_s}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

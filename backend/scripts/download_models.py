"""Download Whisper 'base' and small English Vosk model into resources/models/ for offline STT."""

from __future__ import annotations

import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
MODELS_DIR = REPO_ROOT / "resources" / "models"

VOSK_CANDIDATES = [
    ("vosk-model-small-en-in-0.4", "https://alphacephei.com/vosk/models/vosk-model-small-en-in-0.4.zip"),
    ("vosk-model-small-en-us-0.15", "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"),
]


def _dir_size_mb(path: Path) -> float:
    return round(sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) / (1024 * 1024), 2)


def download_whisper() -> Path:
    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model

    out_dir = MODELS_DIR / "whisper-base"
    out_dir.mkdir(parents=True, exist_ok=True)
    if not (out_dir / "model.bin").exists():
        print("Downloading faster-whisper 'base' model...", flush=True)
        download_model("base", output_dir=str(out_dir))
    # Verify load + VAD works offline
    _ = WhisperModel(str(out_dir), device="cpu", compute_type="int8")
    print(f"Whisper 'base' ready at {out_dir} ({_dir_size_mb(out_dir)} MB)")
    return out_dir


def download_vosk() -> Path:
    vosk_dir = MODELS_DIR / "vosk"
    if (vosk_dir / "am").exists() or (vosk_dir / "conf").exists():
        print(f"Vosk model already present at {vosk_dir} ({_dir_size_mb(vosk_dir)} MB)")
        return vosk_dir

    vosk_dir.mkdir(parents=True, exist_ok=True)
    for name, url in VOSK_CANDIDATES:
        zip_path = MODELS_DIR / f"{name}.zip"
        try:
            print(f"Downloading Vosk model {name}...", flush=True)
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as resp, open(zip_path, "wb") as fh:
                shutil.copyfileobj(resp, fh)
            tmp_extract = MODELS_DIR / "_vosk_tmp"
            if tmp_extract.exists():
                shutil.rmtree(tmp_extract)
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(tmp_extract)
            inner = tmp_extract / name
            src = inner if inner.exists() else next(tmp_extract.iterdir())
            for item in src.iterdir():
                dest = vosk_dir / item.name
                if dest.exists():
                    shutil.rmtree(dest) if dest.is_dir() else dest.unlink()
                shutil.move(str(item), str(dest))
            shutil.rmtree(tmp_extract, ignore_errors=True)
            zip_path.unlink(missing_ok=True)
            print(f"Vosk ready at {vosk_dir} ({_dir_size_mb(vosk_dir)} MB)")
            return vosk_dir
        except Exception as exc:
            print(f"Failed {name}: {exc}")
            zip_path.unlink(missing_ok=True)
    raise RuntimeError("Could not download any Vosk English model.")


def main() -> None:
    download_whisper()
    download_vosk()


if __name__ == "__main__":
    main()


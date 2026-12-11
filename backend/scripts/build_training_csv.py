"""Build a clean training CSV from labelled crs_training_rows for train_crs_multimodal.py."""

from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
from typing import Any

import certifi
from dotenv import load_dotenv
from pymongo import MongoClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
SCHEMA_PATH = REPO_ROOT / "ml-notebooks" / "crs_schema.json"


def build_training_csv(docs: list[dict[str, Any]], out_path: Path, schema_path: Path = SCHEMA_PATH) -> int:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    feature_names = [f["name"] for f in schema["features"]]
    target = schema["label"]
    fieldnames = [*feature_names, target]

    labelled = [d for d in docs if d.get(target) in (0, 1)]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for doc in labelled:
            writer.writerow({col: doc.get(col) for col in fieldnames})
    return len(labelled)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build training CSV from labelled crs_training_rows.")
    parser.add_argument("--out", type=str, default=str(REPO_ROOT / "resources" / "processed" / "crs_pilot_training.csv"))
    args = parser.parse_args()

    load_dotenv(BACKEND_DIR / ".env")
    uri = os.getenv("MONGODB_URI", "").strip()
    if not uri:
        raise RuntimeError("MONGODB_URI missing in backend/.env")

    client = MongoClient(uri, tlsCAFile=certifi.where(), serverSelectionTimeoutMS=10000)
    try:
        db = client.get_default_database()
        if db is None:
            db = client["careergpt"]
        docs = list(db["crs_training_rows"].find({"panel_pass": {"$in": [0, 1]}}, {"_id": 0}))
    finally:
        client.close()

    count = build_training_csv(docs, Path(args.out))
    print(f"Wrote {count} labelled training row(s) to {args.out}")


if __name__ == "__main__":
    main()

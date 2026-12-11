"""Export anonymized crs_training_rows to CSV for faculty/T&P panel labelling."""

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


def export_rows(docs: list[dict[str, Any]], out_path: Path, schema_path: Path = SCHEMA_PATH) -> int:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    feature_names = [f["name"] for f in schema["features"]]
    fieldnames = ["pseudo_id", "created_at", *feature_names, "panel_pass"]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for doc in docs:
            row = {col: doc.get(col, "") for col in fieldnames}
            if row["panel_pass"] is None:
                row["panel_pass"] = ""
            writer.writerow(row)
    return len(docs)


def main() -> None:
    parser = argparse.ArgumentParser(description="Export anonymized CRS pilot rows for panel labelling.")
    parser.add_argument("--out", type=str, default=str(REPO_ROOT / "resources" / "processed" / "pilot_export.csv"))
    parser.add_argument("--unlabelled-only", action="store_true")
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
        query = {"panel_pass": None} if args.unlabelled_only else {}
        docs = list(db["crs_training_rows"].find(query, {"_id": 0}))
    finally:
        client.close()

    count = export_rows(docs, Path(args.out))
    print(f"Exported {count} pilot row(s) to {args.out}")


if __name__ == "__main__":
    main()

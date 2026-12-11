"""Import faculty/T&P panel_pass labels from a CSV back into crs_training_rows."""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
from typing import Any

import certifi
from dotenv import load_dotenv
from pymongo import MongoClient

BACKEND_DIR = Path(__file__).resolve().parents[1]


def import_labels_from_csv(csv_path: Path, db: Any) -> dict[str, int]:
    updated = 0
    skipped = 0
    with csv_path.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            pseudo_id = (row.get("pseudo_id") or "").strip()
            raw_label = (row.get("panel_pass") or "").strip()
            if not pseudo_id or raw_label == "":
                skipped += 1
                continue
            if raw_label not in {"0", "1"}:
                skipped += 1
                continue
            query: dict[str, Any] = {"pseudo_id": pseudo_id}
            created_at = (row.get("created_at") or "").strip()
            if created_at:
                query["created_at"] = created_at
            db["crs_training_rows"].update_one(query, {"$set": {"panel_pass": int(raw_label)}})
            updated += 1
    return {"updated": updated, "skipped": skipped}


def main() -> None:
    parser = argparse.ArgumentParser(description="Import panel_pass labels into MongoDB crs_training_rows.")
    parser.add_argument("--csv", type=str, required=True)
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
        stats = import_labels_from_csv(Path(args.csv), db)
    finally:
        client.close()

    print(f"Imported labels: updated={stats['updated']}, skipped={stats['skipped']}")


if __name__ == "__main__":
    main()

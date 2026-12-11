"""Export stored interview answers to docs/results/judge_eval_sheet.csv and score filled ratings."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from pymongo import MongoClient
from scipy.stats import spearmanr
from sklearn.metrics import cohen_kappa_score

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
load_dotenv(BACKEND_ROOT / ".env")


def export_sheet(out_path: Path) -> None:
    uri = os.getenv("MONGODB_URI", "").strip()
    if not uri:
        print("MONGODB_URI not set; cannot export stored answers.")
        return
    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    db = client.get_default_database()
    if db is None:
        db = client["careergpt"]
    rows = []
    for rep in db["interview_reports"].find({}).limit(30):
        for pq in rep.get("per_question", []):
            rub = pq.get("rubric") or {}
            mean_rub = round(sum(rub.values()) / 4.0, 2) if rub else 0.0
            rows.append({
                "report_id": rep.get("report_id"),
                "question_id": pq.get("question_id"),
                "question": pq.get("question"),
                "transcript": pq.get("transcript"),
                "judge_mean_rubric": mean_rub,
                "scoring_mode": pq.get("scoring_mode"),
                "rater1": "",
                "rater2": "",
                "rater3": "",
            })
            if len(rows) >= 30:
                break
        if len(rows) >= 30:
            break
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"Exported {len(rows)} answers to {out_path}")


def score_sheet(sheet_path: Path) -> None:
    df = pd.read_csv(sheet_path)
    rater_cols = ["rater1", "rater2", "rater3"]
    rated = df.dropna(subset=rater_cols, how="all").copy()
    if rated.empty:
        print("No human ratings filled in judge_eval_sheet.csv yet.")
        return
    for c in rater_cols:
        rated[c] = pd.to_numeric(rated[c], errors="coerce")
    rated["human_mean"] = rated[rater_cols].mean(axis=1)
    rho, pval = spearmanr(rated["human_mean"], rated["judge_mean_rubric"])
    mae = float(np.mean(np.abs(rated["human_mean"] - rated["judge_mean_rubric"])))
    kappas = []
    for a, b in [("rater1", "rater2"), ("rater1", "rater3"), ("rater2", "rater3")]:
        sub = rated[[a, b]].dropna()
        if len(sub) >= 2:
            kappas.append(cohen_kappa_score(sub[a].round().astype(int), sub[b].round().astype(int)))
    print(f"n={len(rated)} | Spearman rho={rho:.4f} (p={pval:.4g}) | MAE={mae:.3f} | avg kappa={np.mean(kappas) if kappas else None}")


def main() -> None:
    out_path = REPO_ROOT / "docs" / "results" / "judge_eval_sheet.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "score":
        score_sheet(out_path)
    else:
        export_sheet(out_path)


if __name__ == "__main__":
    main()

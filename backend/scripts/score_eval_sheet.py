"""Score filled human evaluation sheet (jobs_eval_sheet.csv) -> precision@5, nDCG@5, Cohen's kappa."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score

REPO_ROOT = Path(__file__).resolve().parents[2]


def _dcg(rels: list[float]) -> float:
    return sum(r / math.log2(idx + 2) for idx, r in enumerate(rels))


def main() -> None:
    results_dir = REPO_ROOT / "docs" / "results"
    sheet_path = results_dir / "jobs_eval_sheet.csv"
    if not sheet_path.exists():
        print(f"Missing {sheet_path}. Run validate_jobs.py first.")
        sys.exit(1)

    df = pd.read_csv(sheet_path)
    rater_cols = [c for c in ("rater1", "rater2", "rater3") if c in df.columns]
    rated = df.dropna(subset=rater_cols, how="all").copy()
    if rated.empty:
        print("No ratings filled in jobs_eval_sheet.csv yet. Ask raters to enter 0, 1, or 2 in rater1/rater2/rater3.")
        sys.exit(0)

    for c in rater_cols:
        rated[c] = pd.to_numeric(rated[c], errors="coerce")

    rated["mean_rel"] = rated[rater_cols].mean(axis=1)
    p5_relevant = []
    p5_strict = []
    ndcg5_list = []

    for _, grp in rated.groupby("profile_id"):
        grp_sorted = grp.sort_values("rank").head(5)
        rels = grp_sorted["mean_rel"].fillna(0).tolist()
        p5_relevant.append(sum(1 for r in rels if r >= 1.0) / len(rels))
        p5_strict.append(sum(1 for r in rels if r >= 1.5) / len(rels))
        ideal = sorted(rels, reverse=True)
        idcg = _dcg(ideal)
        ndcg5_list.append(_dcg(rels) / idcg if idcg > 0 else 0.0)

    kappas = []
    pairs = [("rater1", "rater2"), ("rater1", "rater3"), ("rater2", "rater3")]
    for a, b in pairs:
        sub = rated[[a, b]].dropna()
        if len(sub) >= 2:
            kappas.append(cohen_kappa_score(sub[a].astype(int), sub[b].astype(int)))

    summary = pd.DataFrame([{
        "profiles_rated": int(rated["profile_id"].nunique()),
        "rows_rated": int(len(rated)),
        "precision_at_5_rel_ge_1": round(float(np.mean(p5_relevant)), 4),
        "precision_at_5_strict_ge_1_5": round(float(np.mean(p5_strict)), 4),
        "ndcg_at_5": round(float(np.mean(ndcg5_list)), 4),
        "avg_pairwise_cohens_kappa": round(float(np.mean(kappas)), 4) if kappas else None,
    }])
    out_path = results_dir / "jobs_eval_results.csv"
    summary.to_csv(out_path, index=False)
    print(summary.to_string(index=False))
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()

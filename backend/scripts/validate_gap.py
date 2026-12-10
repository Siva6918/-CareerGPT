"""Validate Skill Gap distribution: 100 IT resumes vs 100 unrelated resumes against Full Stack Developer."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from modules.resume.parser import _clean_text
from modules.resume.scorer import build_track_target
from modules.skills.mapper import get_display_name, get_skills_mapper

SEED = 42
UNRELATED_CATS = {"CHEF", "AGRICULTURE", "APPAREL", "BANKING", "FITNESS"}


def main() -> None:
    models_dir = str(REPO_ROOT / "resources" / "models")
    results_dir = REPO_ROOT / "docs" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    mapper = get_skills_mapper(models_dir)
    target = build_track_target("track:full-stack", models_dir)
    req = target["required_skills"]
    total_w = sum(float(r["importance"]) for r in req)

    resumes_csv = REPO_ROOT / "resources" / "datasets" / "resumes" / "Resume" / "Resume.csv"
    df = pd.read_csv(resumes_csv)
    it_df = df[df["Category"] == "INFORMATION-TECHNOLOGY"].sample(n=100, random_state=SEED).assign(is_it=1)
    non_it_pool = df[df["Category"].isin(UNRELATED_CATS)]
    non_it_df = non_it_pool.sample(n=100, random_state=SEED).assign(is_it=0)
    eval_df = pd.concat([it_df, non_it_df], ignore_index=True)

    rows = []
    for _, row in eval_df.iterrows():
        clean = _clean_text(str(row["Resume_str"]))
        found_low = {get_display_name(s).lower() for s in mapper.extract_skills(clean)}
        cov_w = sum(
            float(r["importance"])
            for r in req
            if (r.get("display_name") or r["name"]).lower() in found_low or r["name"].lower() in found_low
        )
        cov = (cov_w / total_w) if total_w > 0 else 1.0
        gap = round(1.0 - cov, 4)
        rows.append({
            "id": row["ID"],
            "category": row["Category"],
            "is_it": int(row["is_it"]),
            "gap_ratio": gap,
            "coverage_pct": round(cov * 100, 1),
        })

    out_df = pd.DataFrame(rows)
    out_path = results_dir / "skillgap_validation.csv"
    out_df.to_csv(out_path, index=False)

    it_gaps = out_df[out_df["is_it"] == 1]["gap_ratio"]
    non_gaps = out_df[out_df["is_it"] == 0]["gap_ratio"]
    print(f"IT (n=100) gap_ratio -> mean={it_gaps.mean():.4f}, median={it_gaps.median():.4f}, std={it_gaps.std():.4f}")
    print(f"Unrelated (n=100) gap_ratio -> mean={non_gaps.mean():.4f}, median={non_gaps.median():.4f}, std={non_gaps.std():.4f}")
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()

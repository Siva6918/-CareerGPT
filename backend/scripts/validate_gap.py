"""Validate Skill Gap distribution (v2: CORE top-10 + developer-like IT subset vs unrelated, preserving v1)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from modules.resume.parser import _clean_text
from modules.resume.scorer import build_track_target
from modules.skills.mapper import get_display_name, get_skills_mapper

SEED = 42
UNRELATED_CATS = {"CHEF", "AGRICULTURE", "APPAREL", "BANKING", "FITNESS"}
DEV_LIKE_RE = re.compile(
    r"\b(software developer|software engineer|web developer|full[- ]?stack|front[- ]?end|back[- ]?end|"
    r"python|java|javascript|typescript|react|node\.js|angular|sql|c\+\+|html|css|git|docker)\b",
    re.IGNORECASE,
)


def main() -> None:
    models_dir = str(REPO_ROOT / "resources" / "models")
    results_dir = REPO_ROOT / "docs" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    out_path = results_dir / "skillgap_validation.csv"

    mapper = get_skills_mapper(models_dir)
    target = build_track_target("track:full-stack", models_dir)
    core_req = sorted(target["required_skills"], key=lambda r: float(r["importance"]), reverse=True)[:10]
    total_w = sum(float(r["importance"]) for r in core_req)

    resumes_csv = REPO_ROOT / "resources" / "datasets" / "resumes" / "Resume" / "Resume.csv"
    df = pd.read_csv(resumes_csv)
    it_pool = df[df["Category"] == "INFORMATION-TECHNOLOGY"]
    dev_like_pool = it_pool[it_pool["Resume_str"].astype(str).str.contains(DEV_LIKE_RE, na=False)]
    print(f"Developer-like IT resumes in pool: {len(dev_like_pool)} / {len(it_pool)}")

    dev_df = dev_like_pool.sample(n=min(100, len(dev_like_pool)), random_state=SEED).assign(is_it=1)
    non_it_pool = df[df["Category"].isin(UNRELATED_CATS)]
    non_it_df = non_it_pool.sample(n=100, random_state=SEED).assign(is_it=0)
    eval_df = pd.concat([dev_df, non_it_df], ignore_index=True)

    v2_rows = []
    for _, row in eval_df.iterrows():
        clean = _clean_text(str(row["Resume_str"]))
        found_low = {get_display_name(s).lower() for s in mapper.extract_skills(clean)}
        cov_w = sum(
            float(r["importance"])
            for r in core_req
            if (r.get("display_name") or r["name"]).lower() in found_low or r["name"].lower() in found_low
        )
        cov = (cov_w / total_w) if total_w > 0 else 1.0
        gap = round(1.0 - cov, 4)
        v2_rows.append({
            "version": "v2",
            "subset": "developer_like" if int(row["is_it"]) == 1 else "unrelated",
            "id": row["ID"],
            "category": row["Category"],
            "is_it": int(row["is_it"]),
            "gap_ratio": gap,
            "coverage_pct": round(cov * 100, 1),
        })

    existing_v1 = pd.DataFrame()
    if out_path.exists():
        old_df = pd.read_csv(out_path)
        if "version" not in old_df.columns:
            old_df["version"] = "v1"
            old_df["subset"] = old_df["is_it"].map({1: "all_it", 0: "unrelated"})
        existing_v1 = old_df[old_df["version"] == "v1"].copy()

    v2_df = pd.DataFrame(v2_rows)
    combined = pd.concat([existing_v1, v2_df], ignore_index=True)
    combined.to_csv(out_path, index=False)

    dev_gaps = v2_df[v2_df["is_it"] == 1]["gap_ratio"]
    non_gaps = v2_df[v2_df["is_it"] == 0]["gap_ratio"]
    auc = roc_auc_score(v2_df["is_it"], 1.0 - v2_df["gap_ratio"])
    print(f"v2 Developer-like (n={len(dev_gaps)}) CORE gap_ratio -> mean={dev_gaps.mean():.4f}, median={dev_gaps.median():.4f}")
    print(f"v2 Unrelated (n={len(non_gaps)}) CORE gap_ratio -> mean={non_gaps.mean():.4f}, median={non_gaps.median():.4f}")
    print(f"v2 ROC-AUC (1 - gap_ratio separating developer-like vs unrelated): {auc:.4f}")
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()

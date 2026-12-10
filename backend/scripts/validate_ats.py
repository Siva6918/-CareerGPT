"""Calibrate semantic bounds and validate ATS separation (IT vs unrelated resumes)."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

try:
    import matplotlib.pyplot as plt
except ImportError:
    plt = None
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import modules.resume.config as resume_cfg
import modules.resume.scorer as resume_scorer
from modules.resume.parser import _clean_text, _extract_sections
from modules.resume.scorer import build_role_target, compute_semantic_similarity, score_resume

SEED = 42
UNRELATED_CATS = {"CHEF", "AGRICULTURE", "APPAREL", "BANKING", "FITNESS"}


def _to_parsed(text: str) -> dict:
    clean = _clean_text(text)
    sections = _extract_sections(clean)
    words = clean.split()
    return {
        "safe_filename": "kaggle_sample.txt",
        "kind": "pdf",
        "text": clean,
        "sections": sections,
        "signals": {
            "has_email": "@" in clean,
            "has_phone": bool(re.search(r"\d{7,}", clean)),
            "has_linkedin": "linkedin.com" in clean.lower(),
            "has_github": "github.com" in clean.lower(),
        },
        "detected_links": {"linkedin": None, "github": None},
        "stats": {
            "pages": max(1, round(len(words) / 420)),
            "words": len(words),
            "bullets": clean.count("\n- "),
            "action_verb_pct": 35.0,
            "quantified_pct": 25.0,
            "ocr_used": False,
            "ocr_pages": 0,
            "ocr_confidence": None,
        },
    }


def main() -> None:
    resumes_csv = REPO_ROOT / "resources" / "datasets" / "resumes" / "Resume" / "Resume.csv"
    models_dir = str(REPO_ROOT / "resources" / "models")
    results_dir = REPO_ROOT / "docs" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(resumes_csv)
    it_df = df[df["Category"] == "INFORMATION-TECHNOLOGY"].sample(
        n=min(150, int((df["Category"] == "INFORMATION-TECHNOLOGY").sum())),
        random_state=SEED,
    )
    non_it_pool = df[df["Category"].isin(UNRELATED_CATS)]
    non_it_df = non_it_pool.sample(n=min(150, len(non_it_pool)), random_state=SEED)

    it_df = it_df.assign(is_it=1)
    non_it_df = non_it_df.assign(is_it=0)
    combined = pd.concat([it_df, non_it_df], ignore_index=True)

    target = build_role_target("15-1252.00", db=None, models_dir=models_dir)
    assert target is not None, "15-1252.00 (Software Developers) missing in role_requirements.json"

    # Split 50/50 per group: calibration half vs held-out evaluation half
    cal_it = it_df.iloc[: len(it_df) // 2]
    cal_non = non_it_df.iloc[: len(non_it_df) // 2]
    eval_df = pd.concat([it_df.iloc[len(it_df) // 2 :], non_it_df.iloc[len(non_it_df) // 2 :]], ignore_index=True)

    cal_non_sims = [compute_semantic_similarity(_clean_text(str(t)), target["target_text"], models_dir) for t in cal_non["Resume_str"]]
    cal_it_sims = [compute_semantic_similarity(_clean_text(str(t)), target["target_text"], models_dir) for t in cal_it["Resume_str"]]

    sim_low = round(float(np.median(cal_non_sims)), 4)
    sim_high = round(float(np.percentile(cal_it_sims, 90)), 4)
    print(f"Calibrated semantic bounds: SEMANTIC_SIM_LOW={sim_low}, SEMANTIC_SIM_HIGH={sim_high}")

    # Persist into config.py and update active module constants
    cfg_path = BACKEND_ROOT / "modules" / "resume" / "config.py"
    cfg_text = cfg_path.read_text(encoding="utf-8")
    cfg_text = re.sub(r"SEMANTIC_SIM_LOW\s*=\s*[0-9.]+", f"SEMANTIC_SIM_LOW = {sim_low}", cfg_text)
    cfg_text = re.sub(r"SEMANTIC_SIM_HIGH\s*=\s*[0-9.]+", f"SEMANTIC_SIM_HIGH = {sim_high}", cfg_text)
    cfg_path.write_text(cfg_text, encoding="utf-8")
    resume_cfg.SEMANTIC_SIM_LOW = sim_low
    resume_cfg.SEMANTIC_SIM_HIGH = sim_high
    resume_scorer.SEMANTIC_SIM_LOW = sim_low
    resume_scorer.SEMANTIC_SIM_HIGH = sim_high

    rows = []
    for _, row in eval_df.iterrows():
        parsed = _to_parsed(str(row["Resume_str"]))
        res = score_resume(parsed, target, models_dir)
        bd = res["breakdown"]
        rows.append(
            {
                "id": row["ID"],
                "category": row["Category"],
                "is_it": int(row["is_it"]),
                "ats_score": res["ats_score"],
                "skill_coverage": bd["skill_coverage"]["score"],
                "semantic_match": bd["semantic_match"]["score"],
                "section_completeness": bd["section_completeness"]["score"],
                "format_quality": bd["format_quality"]["score"],
            }
        )

    out_df = pd.DataFrame(rows)
    out_df.to_csv(results_dir / "ats_validation.csv", index=False)

    it_mean = float(out_df[out_df["is_it"] == 1]["ats_score"].mean())
    non_mean = float(out_df[out_df["is_it"] == 0]["ats_score"].mean())
    print(f"Held-out mean ATS score -> IT: {it_mean:.2f} | Unrelated: {non_mean:.2f}")

    for col in ["ats_score", "skill_coverage", "semantic_match", "section_completeness", "format_quality"]:
        auc = float(roc_auc_score(out_df["is_it"], out_df[col]))
        print(f"ROC-AUC ({col}): {auc:.4f}")

    if plt is not None:
        fig, ax = plt.subplots(figsize=(7, 4.5))
        out_df.boxplot(column="ats_score", by="is_it", ax=ax)
        ax.set_xticklabels(["Unrelated (Non-IT)", "IT (Software)"])
        ax.set_title("Held-Out ATS Score: IT vs Unrelated Resumes")
        ax.set_ylabel("ATS Score (0-100)")
        plt.suptitle("")
        plt.tight_layout()
        plt.savefig(results_dir / "ats_validation_boxplot.png", dpi=150)
        plt.close()


if __name__ == "__main__":
    main()

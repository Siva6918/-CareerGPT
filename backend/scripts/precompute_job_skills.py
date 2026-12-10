"""Precompute canonical tech skills for all 7,376 indexed job postings into resources/models/jobs_skills.parquet."""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path

import pandas as pd

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from modules.skills.mapper import get_display_name, get_skills_mapper, resolve_models_dir


def main() -> None:
    t0 = time.perf_counter()
    mdir = resolve_models_dir(REPO_ROOT / "resources" / "models")
    meta_path = mdir / "jobs_meta.parquet"
    out_path = mdir / "jobs_skills.parquet"

    meta = pd.read_parquet(meta_path).reset_index(drop=True)
    mapper = get_skills_mapper(mdir)

    # Single-pass compiled regex over valid canonical aliases for fast batch extraction
    sorted_aliases = sorted(mapper.alias_to_canonical.keys(), key=len, reverse=True)
    valid_aliases = [
        a
        for a in sorted_aliases
        if (len(a) >= 2 or a in {"c", "r"}) and not mapper._is_stoplisted(a)
    ]
    grp = "|".join(re.escape(a) for a in valid_aliases)
    all_re = re.compile(rf"(?<![A-Za-z0-9_])(?:{grp})(?![A-Za-z0-9_])", re.IGNORECASE)

    rows = []
    for _, rec in meta.iterrows():
        text = f"{rec.get('title') or ''} {rec.get('skills') or ''} {rec.get('snippet') or ''}"
        found: list[str] = []
        seen: set[str] = set()
        for m in all_re.finditer(text):
            canon = mapper.alias_to_canonical.get(m.group(0).lower())
            if not canon:
                continue
            disp = get_display_name(canon)
            if disp.lower() not in seen:
                seen.add(disp.lower())
                found.append(disp)
        rows.append({"job_id": str(rec["job_id"]), "skills": found})

    out_df = pd.DataFrame(rows)
    out_df.to_parquet(out_path, index=False)
    elapsed = time.perf_counter() - t0
    avg_sk = out_df["skills"].apply(len).mean()
    print(f"Precomputed skills for {len(out_df)} jobs in {elapsed:.2f}s (avg {avg_sk:.2f} skills/job) -> {out_path}")


if __name__ == "__main__":
    main()

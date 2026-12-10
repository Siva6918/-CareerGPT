"""Curated Career Tracks built from indexed job postings + runtime loader."""

from __future__ import annotations

import json
import re
import threading
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from modules.skills.mapper import get_display_name, get_skills_mapper, resolve_models_dir

CURATED_TRACKS: list[dict[str, Any]] = [
    {
        "id": "full-stack",
        "track": "Full Stack Developer",
        "aliases": ["mern", "mean", "full-stack", "full stack", "mern stack developer", "mean stack developer", "full stack engineer"],
        "title_regex": r"\bfull[- ]?stack\b|\bmern\b|\bmean\b",
        "description": "Full stack web developer building frontend interfaces in React or Angular, backend REST APIs in Node.js, Python, or Java, and databases like MongoDB, PostgreSQL, or SQL.",
    },
    {
        "id": "frontend",
        "track": "Frontend Developer",
        "aliases": ["frontend", "front-end", "front end", "react developer", "ui developer", "web developer"],
        "title_regex": r"\bfront[- ]?end\b|\bui developer\b|\breact developer\b|\bangular developer\b",
        "description": "Frontend web developer crafting responsive user interfaces with React, TypeScript, JavaScript, HTML, CSS, Tailwind, Next.js, and REST/GraphQL APIs.",
    },
    {
        "id": "backend",
        "track": "Backend Developer",
        "aliases": ["backend", "back-end", "back end", "api developer", "server-side", "backend engineer"],
        "title_regex": r"\bback[- ]?end\b|\bapi developer\b|\bjava developer\b|\bpython developer\b",
        "description": "Backend software engineer designing scalable microservices, REST APIs, databases (PostgreSQL, MySQL, MongoDB, Redis), authentication, and cloud deployments with Python, Java, Node.js, or Go.",
    },
    {
        "id": "sde",
        "track": "Software Engineer / SDE",
        "aliases": ["sde", "software engineer", "swe", "software developer", "associate software engineer"],
        "title_regex": r"\bsoftware engineer\b|\bsoftware developer\b|\bsde\b|\bswe\b",
        "description": "Software development engineer writing production code in Python, Java, C++, or JavaScript, using Git, SQL, Docker, automated testing, and cloud services.",
    },
    {
        "id": "data-analyst",
        "track": "Data Analyst",
        "aliases": ["data analyst", "business analyst", "bi analyst", "sql analyst", "analytics"],
        "title_regex": r"\bdata analyst\b|\bbusiness intelligence\b|\bbi analyst\b|\banalytics engineer\b",
        "description": "Data analyst querying relational databases with SQL, analyzing datasets in Python or R, and building dashboards in Tableau or Power BI.",
    },
    {
        "id": "ml-ds",
        "track": "Data Scientist / ML Engineer",
        "aliases": ["data scientist", "machine learning", "ml engineer", "ai engineer", "deep learning"],
        "title_regex": r"\bdata scientist\b|\bmachine learning\b|\bml engineer\b|\bai engineer\b",
        "description": "Data scientist and machine learning engineer building predictive models and NLP pipelines with Python, scikit-learn, PyTorch, TensorFlow, Pandas, SQL, and Docker.",
    },
    {
        "id": "devops-cloud",
        "track": "DevOps / Cloud Engineer",
        "aliases": ["devops", "cloud engineer", "sre", "site reliability", "platform engineer"],
        "title_regex": r"\bdevops\b|\bcloud engineer\b|\bsite reliability\b|\bsre\b|\bplatform engineer\b",
        "description": "DevOps and cloud engineer automating CI/CD pipelines, containers, and infrastructure using Docker, Kubernetes, AWS, Terraform, Linux, Jenkins, and Python/Bash.",
    },
    {
        "id": "qa-test",
        "track": "QA / Test Engineer",
        "aliases": ["qa", "test engineer", "sdet", "quality assurance", "automation tester", "qa analyst"],
        "title_regex": r"\bqa\b|\bquality assurance\b|\btest engineer\b|\bsdet\b|\bautomation engineer\b",
        "description": "QA and test automation engineer writing end-to-end and API test suites with Selenium, Playwright, Cypress, Pytest, Java, Python, SQL, and CI/CD tools.",
    },
    {
        "id": "mobile",
        "track": "Android / Mobile Developer",
        "aliases": ["android", "ios", "mobile developer", "flutter", "react native", "mobile engineer"],
        "title_regex": r"\bandroid\b|\bios\b|\bmobile\b|\bflutter\b|\breact native\b",
        "description": "Mobile application developer building Android and iOS apps using Kotlin, Swift, Java, React Native, or Flutter with REST APIs and Git.",
    },
    {
        "id": "cybersecurity",
        "track": "Cybersecurity Analyst",
        "aliases": ["cybersecurity", "security analyst", "infosec", "soc analyst", "appsec"],
        "title_regex": r"\bcybersecurity\b|\bsecurity analyst\b|\bsecurity engineer\b|\binfosec\b|\bsoc analyst\b",
        "description": "Cybersecurity analyst monitoring threats, securing cloud and Linux infrastructure, running vulnerability assessments, and using Python, Splunk, and AWS security tools.",
    },
]

_TRACKS_LOCK = threading.Lock()
_TRACKS_CACHE: dict[str, dict[str, Any]] | None = None


def get_track_requirements(models_dir: str | Path | None = None) -> dict[str, dict[str, Any]]:
    """Load cached track_requirements.json keyed by track id."""
    global _TRACKS_CACHE
    if _TRACKS_CACHE is not None:
        return _TRACKS_CACHE
    with _TRACKS_LOCK:
        if _TRACKS_CACHE is None:
            path = resolve_models_dir(models_dir) / "track_requirements.json"
            if path.exists():
                items = json.loads(path.read_text(encoding="utf-8"))
                _TRACKS_CACHE = {t["id"]: t for t in items}
            else:
                _TRACKS_CACHE = {}
    return _TRACKS_CACHE


def build_track_requirements(models_dir: str | Path | None = None) -> list[dict[str, Any]]:
    """Build track_requirements.json from jobs_meta.parquet + postings.csv descriptions."""
    mdir = resolve_models_dir(models_dir)
    repo_root = mdir.parents[1]
    jobs_meta = pd.read_parquet(mdir / "jobs_meta.parquet")
    postings_csv = repo_root / "resources" / "datasets" / "jobs" / "postings.csv"

    print("Loading jobs_meta and postings.csv descriptions...", flush=True)
    desc_map: dict[Any, str] = {}
    if postings_csv.exists():
        wanted_ids = set(jobs_meta["job_id"].tolist())
        for chunk in pd.read_csv(postings_csv, usecols=["job_id", "description"], chunksize=10000):
            sub = chunk[chunk["job_id"].isin(wanted_ids)]
            for _, row in sub.iterrows():
                txt = re.sub(r"<[^>]+>", " ", str(row["description"] or ""))
                desc_map[row["job_id"]] = re.sub(r"\s+", " ", txt).strip()
    print(f"Loaded {len(desc_map)} descriptions. Loading skills mapper & FAISS...", flush=True)

    jobs_meta["full_text"] = jobs_meta.apply(
        lambda r: f"{r['title']} | {r.get('skills', '')} | {desc_map.get(r['job_id'], r.get('snippet', ''))}",
        axis=1,
    )

    mapper = get_skills_mapper(mdir)
    import faiss

    jobs_index = faiss.read_index(str(mdir / "jobs.faiss"))
    job_vecs = jobs_index.reconstruct_n(0, jobs_index.ntotal)

    # First select posting indices per track using title regex + FAISS cosine similarity
    track_indices: list[tuple[dict[str, Any], np.ndarray]] = []
    needed_indices: set[int] = set()
    for trk in CURATED_TRACKS:
        pat = re.compile(trk["title_regex"], re.IGNORECASE)
        title_mask = jobs_meta["title"].astype(str).str.contains(pat, na=False).to_numpy()
        trk_vec = mapper.encode_texts([f"{trk['track']}. {trk['description']}"])[0]
        sims = job_vecs @ trk_vec
        selected_mask = title_mask | (sims >= 0.48)
        idxs = np.where(selected_mask)[0]
        if len(idxs) < 25:
            idxs = np.argsort(-sims)[:100]
        track_indices.append((trk, idxs))
        needed_indices.update(int(i) for i in idxs)

    print(f"Selected {len(needed_indices)} unique postings across {len(CURATED_TRACKS)} tracks. Extracting skills...", flush=True)
    # Build single compiled regex over valid aliases for fast 1-pass skill extraction
    sorted_aliases = sorted(mapper.alias_to_canonical.keys(), key=len, reverse=True)
    valid_aliases = [a for a in sorted_aliases if (len(a) >= 2 or a in {"c", "r"}) and not mapper._is_stoplisted(a)]
    grp = "|".join(re.escape(a) for a in valid_aliases)
    all_re = re.compile(rf"(?<![A-Za-z0-9_])(?:{grp})(?![A-Za-z0-9_])", re.IGNORECASE)

    posting_skills: dict[int, set[str]] = {}
    full_texts = jobs_meta["full_text"].tolist()
    for idx in needed_indices:
        txt = full_texts[idx]
        found: set[str] = set()
        for m in all_re.finditer(txt):
            canon = mapper.alias_to_canonical.get(m.group(0).lower())
            if canon:
                found.add(canon)
        posting_skills[idx] = found

    output: list[dict[str, Any]] = []
    for trk, idxs in track_indices:

        n_postings = int(len(idxs))
        counts: Counter[str] = Counter()
        for i in idxs:
            for sk in posting_skills[int(i)]:
                counts[sk] += 1

        min_count = max(1, int(np.ceil(0.08 * n_postings)))
        skills_out = []
        for sk_name, cnt in counts.most_common():
            if cnt < min_count:
                continue
            share = round(cnt / n_postings, 4)
            skills_out.append({
                "name": sk_name,
                "display_name": get_display_name(sk_name),
                "share": share,
            })
            if len(skills_out) >= 20:
                break

        record = {
            "id": trk["id"],
            "track": trk["track"],
            "aliases": trk["aliases"],
            "description": trk["description"],
            "n_postings": n_postings,
            "source_note": "LinkedIn job postings 2023-24 sample",
            "skills": skills_out,
        }
        output.append(record)
        print(f"\n=== Track: {trk['track']} ({n_postings} postings) ===")
        print([(s["display_name"], f"{round(s['share']*100)}%") for s in skills_out])

    out_path = mdir / "track_requirements.json"
    out_path.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {len(output)} tracks to {out_path}")
    return output


if __name__ == "__main__":
    import sys

    backend_root = Path(__file__).resolve().parents[2]
    if str(backend_root) not in sys.path:
        sys.path.insert(0, str(backend_root))
    build_track_requirements()

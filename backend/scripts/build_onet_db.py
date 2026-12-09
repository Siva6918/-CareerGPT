"""Build processed O*NET 31.0 role database (JSON + MongoDB upsert)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import certifi
import pandas as pd
from dotenv import load_dotenv
from pymongo import ASCENDING, MongoClient, UpdateOne


def normalize_text(value: Any) -> str:
    """Return stripped lowercase string for matching."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip().lower()


def read_onet_tsv(path: Path) -> pd.DataFrame:
    """Read a tab-separated O*NET 31.0 text file."""
    return pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False)


def build_rated_map(df: pd.DataFrame) -> dict[str, list[dict[str, Any]]]:
    """Merge IM (importance) and LV (level) rows by occupation and element."""
    filtered = df[df["Scale ID"].isin(["IM", "LV"])].copy()
    filtered["Data Value"] = pd.to_numeric(filtered["Data Value"], errors="coerce")

    pivoted = (
        filtered.pivot_table(
            index=["O*NET-SOC Code", "Element ID", "Element Name"],
            columns="Scale ID",
            values="Data Value",
            aggfunc="first",
        )
        .reset_index()
    )

    result: dict[str, list[dict[str, Any]]] = {}
    for soc_code, group in pivoted.groupby("O*NET-SOC Code", sort=False):
        items: list[dict[str, Any]] = []
        for _, row in group.iterrows():
            name = str(row["Element Name"]).strip()
            imp = None if pd.isna(row.get("IM")) else round(float(row["IM"]), 2)
            lvl = None if pd.isna(row.get("LV")) else round(float(row["LV"]), 2)
            items.append(
                {
                    "name": name,
                    "name_norm": normalize_text(name),
                    "importance": imp,
                    "level": lvl,
                }
            )
        items.sort(
            key=lambda x: (
                x["importance"] if x["importance"] is not None else -1.0,
                x["level"] if x["level"] is not None else -1.0,
            ),
            reverse=True,
        )
        result[str(soc_code).strip()] = items
    return result


def build_tech_skills_map(df: pd.DataFrame) -> dict[str, list[dict[str, Any]]]:
    """Group Software Skills.txt rows by occupation."""
    result: dict[str, list[dict[str, Any]]] = {}
    for soc_code, group in df.groupby("O*NET-SOC Code", sort=False):
        seen: set[tuple[str, str]] = set()
        items: list[dict[str, Any]] = []
        for _, row in group.iterrows():
            category = str(row["Element Name"]).strip()
            name = str(row["Workplace Example"]).strip()
            if not name:
                continue
            key = (normalize_text(category), normalize_text(name))
            if key in seen:
                continue
            seen.add(key)
            items.append(
                {
                    "category": category,
                    "category_norm": normalize_text(category),
                    "name": name,
                    "name_norm": normalize_text(name),
                    "hot_technology": str(row["Hot Technology"]).strip().upper() == "Y",
                }
            )
        result[str(soc_code).strip()] = items
    return result


def build_tasks_map(df: pd.DataFrame, limit: int = 10) -> dict[str, list[str]]:
    """Collect the first `limit` task statements per occupation."""
    result: dict[str, list[str]] = {}
    for soc_code, group in df.groupby("O*NET-SOC Code", sort=False):
        tasks = [str(t).strip() for t in group["Task"].tolist() if str(t).strip()]
        result[str(soc_code).strip()] = tasks[:limit]
    return result


def build_alt_titles_map(
    reported_df: pd.DataFrame, job_titles_df: pd.DataFrame
) -> dict[str, list[str]]:
    """Collect deduplicated alternate titles per occupation."""
    result: dict[str, list[str]] = {}
    seen_by_soc: dict[str, set[str]] = {}

    def add_titles(df: pd.DataFrame, col: str) -> None:
        for soc_code, group in df.groupby("O*NET-SOC Code", sort=False):
            soc = str(soc_code).strip()
            bucket = result.setdefault(soc, [])
            seen = seen_by_soc.setdefault(soc, set())
            for raw in group[col].tolist():
                title = str(raw).strip()
                norm = normalize_text(title)
                if title and norm not in seen:
                    seen.add(norm)
                    bucket.append(title)

    add_titles(reported_df, "Reported Job Title")
    add_titles(job_titles_df, "Job Title")
    return result


def upsert_to_mongodb(roles: list[dict[str, Any]], env_path: Path) -> int:
    """Upsert role documents into MongoDB `onet_roles` collection."""
    load_dotenv(dotenv_path=env_path)
    mongo_uri = os.getenv("MONGODB_URI", "").strip()
    if not mongo_uri:
        raise RuntimeError("MONGODB_URI is missing in backend/.env")

    client = MongoClient(
        mongo_uri,
        tlsCAFile=certifi.where(),
        serverSelectionTimeoutMS=15000,
    )
    try:
        db = client.get_default_database()
        if db is None:
            db = client["careergpt"]
        collection = db["onet_roles"]
        collection.create_index([("soc_code", ASCENDING)], unique=True)

        ops = [
            UpdateOne({"soc_code": role["soc_code"]}, {"$set": role}, upsert=True)
            for role in roles
        ]
        total_written = 0
        batch_size = 500
        for i in range(0, len(ops), batch_size):
            res = collection.bulk_write(ops[i : i + batch_size], ordered=False)
            total_written += res.upserted_count + res.modified_count + res.matched_count
        return collection.count_documents({})
    finally:
        client.close()


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    onet_dir = repo_root / "resources" / "datasets" / "onet"
    output_path = repo_root / "resources" / "processed" / "onet_roles.json"
    env_path = repo_root / "backend" / ".env"

    occ_df = read_onet_tsv(onet_dir / "Occupation Data.txt")
    jz_df = read_onet_tsv(onet_dir / "Job Zones.txt")
    skills_df = read_onet_tsv(onet_dir / "Essential Skills.txt")
    knowledge_df = read_onet_tsv(onet_dir / "Knowledge.txt")
    soft_df = read_onet_tsv(onet_dir / "Software Skills.txt")
    tasks_df = read_onet_tsv(onet_dir / "Task Statements.txt")
    reported_df = read_onet_tsv(onet_dir / "Sample of Reported Titles.txt")
    job_titles_df = read_onet_tsv(onet_dir / "Job Titles.txt")

    job_zone_map: dict[str, int | None] = {}
    for _, row in jz_df.iterrows():
        soc = str(row["O*NET-SOC Code"]).strip()
        jz_val = pd.to_numeric(row["Job Zone"], errors="coerce")
        job_zone_map[soc] = None if pd.isna(jz_val) else int(jz_val)

    skills_map = build_rated_map(skills_df)
    knowledge_map = build_rated_map(knowledge_df)
    tech_skills_map = build_tech_skills_map(soft_df)
    tasks_map = build_tasks_map(tasks_df, limit=10)
    alt_titles_map = build_alt_titles_map(reported_df, job_titles_df)

    roles: list[dict[str, Any]] = []
    for _, row in occ_df.iterrows():
        soc_code = str(row["O*NET-SOC Code"]).strip()
        title = str(row["Title"]).strip()
        description = str(row["Description"]).strip()
        alt_titles = alt_titles_map.get(soc_code, [])

        roles.append(
            {
                "soc_code": soc_code,
                "title": title,
                "title_norm": normalize_text(title),
                "description": description,
                "job_zone": job_zone_map.get(soc_code),
                "is_tech": soc_code.startswith(("15-", "17-")),
                "skills": skills_map.get(soc_code, []),
                "knowledge": knowledge_map.get(soc_code, []),
                "tech_skills": tech_skills_map.get(soc_code, []),
                "tasks": tasks_map.get(soc_code, []),
                "alt_titles": alt_titles,
                "alt_titles_norm": [normalize_text(t) for t in alt_titles],
            }
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(roles, f, indent=2, ensure_ascii=False)

    mongo_count = upsert_to_mongodb(roles, env_path)

    total_roles = len(roles)
    tech_roles = sum(1 for r in roles if r["is_tech"])
    avg_skills = sum(len(r["skills"]) for r in roles) / total_roles if total_roles else 0.0
    avg_tech_skills = (
        sum(len(r["tech_skills"]) for r in roles) / total_roles if total_roles else 0.0
    )

    print("=== O*NET 31.0 Role Database Report ===")
    print(f"Total roles: {total_roles}")
    print(f"Tech roles (is_tech=true): {tech_roles}")
    print(f"Average skills per role: {avg_skills:.2f}")
    print(f"Average tech_skills per role: {avg_tech_skills:.2f}")
    print(f"Saved JSON: {output_path.relative_to(repo_root)}")
    print(f"MongoDB onet_roles count: {mongo_count}")

    target_titles = {"software developers", "web developers"}
    samples = [r for r in roles if r["title_norm"] in target_titles]
    if len(samples) < 3:
        extra = [
            r
            for r in roles
            if r["title_norm"] not in target_titles
            and ("software" in r["title_norm"] or "web" in r["title_norm"])
        ]
        samples.extend(extra[: 3 - len(samples)])

    print("\n=== Sample Records (3) ===")
    for sample in samples[:3]:
        preview = {
            "soc_code": sample["soc_code"],
            "title": sample["title"],
            "title_norm": sample["title_norm"],
            "description": sample["description"],
            "job_zone": sample["job_zone"],
            "is_tech": sample["is_tech"],
            "skills_count": len(sample["skills"]),
            "skills_sample": sample["skills"][:3],
            "knowledge_count": len(sample["knowledge"]),
            "knowledge_sample": sample["knowledge"][:3],
            "tech_skills_count": len(sample["tech_skills"]),
            "tech_skills_sample": sample["tech_skills"][:3],
            "tasks_count": len(sample["tasks"]),
            "tasks_sample": sample["tasks"][:2],
            "alt_titles_count": len(sample["alt_titles"]),
            "alt_titles_sample": sample["alt_titles"][:5],
        }
        print(json.dumps(preview, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

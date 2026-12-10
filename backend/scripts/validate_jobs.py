"""Calibrate job semantic bounds, validate IT vs unrelated separation, benchmark latency, and build human eval sheet."""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import modules.jobs.config as jobs_cfg
from modules.jobs.engine import get_jobs_index
from modules.jobs.service import recommend_jobs_from_query
from modules.resume.parser import _clean_text
from modules.skills.mapper import get_display_name, get_skills_mapper

SEED = 42
UNRELATED_CATS = {"CHEF", "AGRICULTURE", "APPAREL", "BANKING", "FITNESS"}

EVAL_PROFILES = [
    ("MERN Stack Fresher", "Full Stack Developer", ["MongoDB", "Express.js", "React", "Node.js", "JavaScript", "HTML", "CSS", "Git"], "Built a full-stack e-commerce web app using React, Node.js, Express, and MongoDB with JWT authentication."),
    ("Python Django Backend", "Backend Developer", ["Python", "Django", "PostgreSQL", "REST API", "Docker", "Git", "SQL"], "Developed scalable REST APIs in Python and Django backed by PostgreSQL and Docker containers."),
    ("Java Spring Boot", "Backend Developer", ["Java", "Spring Boot", "MySQL", "REST API", "Docker", "Git", "Maven"], "Engineered microservices with Java Spring Boot, Hibernate, MySQL, and automated JUnit tests."),
    ("Data Analyst Fresher", "Data Analyst", ["SQL", "Python", "Power BI", "Tableau", "Excel", "Pandas"], "Analyzed sales datasets with SQL and Python Pandas, building interactive Power BI and Tableau dashboards."),
    ("ML Engineer Intern", "Data Scientist / ML Engineer", ["Python", "PyTorch", "TensorFlow", "Scikit-Learn", "Pandas", "SQL", "Docker"], "Trained NLP and computer vision models in PyTorch and scikit-learn with reproducible ML pipelines."),
    ("DevOps Cloud Fresher", "DevOps / Cloud Engineer", ["AWS", "Docker", "Kubernetes", "Terraform", "CI/CD", "Linux", "Jenkins", "Python"], "Automated CI/CD pipelines with Jenkins and GitHub Actions, deploying containerized apps on AWS EKS."),
    ("Android Mobile Dev", "Android / Mobile Developer", ["Kotlin", "Java", "Android", "REST API", "Git", "SQL"], "Built native Android apps in Kotlin using Jetpack Compose, Retrofit REST APIs, and Room database."),
    ("Frontend React TS", "Frontend Developer", ["React", "TypeScript", "JavaScript", "HTML", "CSS", "Tailwind", "Git"], "Created accessible responsive React and TypeScript interfaces with Tailwind CSS and REST API integration."),
    ("QA Automation SDET", "QA / Test Engineer", ["Selenium", "Pytest", "Python", "Java", "CI/CD", "SQL", "Git"], "Automated end-to-end browser and API regression suites using Selenium, Pytest, and Jenkins."),
    ("Cybersecurity Analyst", "Cybersecurity Analyst", ["Linux", "Python", "AWS", "Splunk", "SQL", "Networking"], "Monitored SIEM alerts in Splunk, audited AWS IAM policies, and automated vulnerability scans in Python."),
    ("Cloud AWS Solutions", "DevOps / Cloud Engineer", ["AWS", "Python", "Terraform", "Docker", "Linux", "SQL"], "Provisioned serverless and containerized cloud infrastructure on AWS using Terraform."),
    ("Full Stack Python React", "Full Stack Developer", ["Python", "Flask", "React", "JavaScript", "PostgreSQL", "Docker", "Git"], "Built a React frontend paired with a Flask REST API and PostgreSQL database."),
    ("React Native Mobile", "Android / Mobile Developer", ["React Native", "React", "JavaScript", "TypeScript", "REST API", "Git"], "Shipped cross-platform iOS and Android features using React Native and TypeScript."),
    ("Backend Go Microservices", "Backend Developer", ["Go", "Docker", "Kubernetes", "PostgreSQL", "Redis", "REST API"], "Implemented high-throughput Go microservices with Redis caching and Kubernetes deployments."),
    ("Data Engineer Fresher", "Data Analyst", ["Python", "SQL", "Spark", "Airflow", "AWS", "Snowflake"], "Built ETL pipelines in Python, Apache Airflow, and Spark loading into Snowflake."),
    ("Angular UI Developer", "Frontend Developer", ["Angular", "TypeScript", "JavaScript", "HTML", "CSS", "REST API"], "Developed enterprise dashboard modules in Angular, RxJS, and TypeScript."),
    ("C++ Systems SDE", "Software Engineer / SDE", ["C++", "C", "Linux", "Python", "Git", "SQL"], "Implemented low-latency data structures and multi-threaded services in C++ on Linux."),
    ("BI & SQL Specialist", "Data Analyst", ["SQL", "Tableau", "Power BI", "Python", "Snowflake"], "Designed dimensional data models in SQL and executive KPI dashboards in Tableau."),
    ("AI & NLP Intern", "Data Scientist / ML Engineer", ["Python", "PyTorch", "TensorFlow", "Git", "Docker", "REST API"], "Fine-tuned transformer embeddings and built semantic search APIs in Python."),
    ("SecOps & Linux Intern", "Cybersecurity Analyst", ["Linux", "Bash", "Python", "Docker", "AWS", "Git"], "Hardened Linux hosts, wrote Bash automation, and reviewed container security scans."),
]


def _update_config_bounds(sim_low: float, sim_high: float) -> None:
    cfg_path = BACKEND_ROOT / "modules" / "jobs" / "config.py"
    txt = cfg_path.read_text(encoding="utf-8")
    txt = re.sub(r"SEMANTIC_SIM_LOW\s*=\s*[0-9.]+", f"SEMANTIC_SIM_LOW = {sim_low}", txt)
    txt = re.sub(r"SEMANTIC_SIM_HIGH\s*=\s*[0-9.]+", f"SEMANTIC_SIM_HIGH = {sim_high}", txt)
    cfg_path.write_text(txt, encoding="utf-8")


def main() -> None:
    models_dir = str(REPO_ROOT / "resources" / "models")
    results_dir = REPO_ROOT / "docs" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    engine = get_jobs_index(models_dir)
    engine.warm_up()
    mapper = get_skills_mapper(models_dir)

    resumes_csv = REPO_ROOT / "resources" / "datasets" / "resumes" / "Resume" / "Resume.csv"
    df = pd.read_csv(resumes_csv)
    it_df = df[df["Category"] == "INFORMATION-TECHNOLOGY"].sample(
        n=min(150, int((df["Category"] == "INFORMATION-TECHNOLOGY").sum())),
        random_state=SEED,
    ).assign(is_it=1)
    non_it_pool = df[df["Category"].isin(UNRELATED_CATS)]
    non_it_df = non_it_pool.sample(n=min(150, len(non_it_pool)), random_state=SEED).assign(is_it=0)

    cal_it = it_df.iloc[: len(it_df) // 2]
    cal_non = non_it_df.iloc[: len(non_it_df) // 2]
    eval_df = pd.concat([it_df.iloc[len(it_df) // 2 :], non_it_df.iloc[len(non_it_df) // 2 :]], ignore_index=True)

    def _top1_sim(text: str) -> float:
        clean = _clean_text(text)
        skills = [get_display_name(s) for s in mapper.extract_skills(clean)[:25]]
        snippet = " ".join(clean.split()[:150])
        q = f"Skills: {', '.join(skills)}. {snippet}".strip()
        scores, _ = engine.search_vectors(q, top_k=1)
        return float(scores[0])

    cal_non_sims = [_top1_sim(str(t)) for t in cal_non["Resume_str"]]
    cal_it_sims = [_top1_sim(str(t)) for t in cal_it["Resume_str"]]
    sim_low = round(float(np.median(cal_non_sims)), 4)
    sim_high = round(float(np.percentile(cal_it_sims, 90)), 4)
    print(f"Calibrated job semantic bounds: SEMANTIC_SIM_LOW={sim_low}, SEMANTIC_SIM_HIGH={sim_high}")

    _update_config_bounds(sim_low, sim_high)
    jobs_cfg.SEMANTIC_SIM_LOW = sim_low
    jobs_cfg.SEMANTIC_SIM_HIGH = sim_high

    eval_rows = []
    for _, row in eval_df.iterrows():
        clean = _clean_text(str(row["Resume_str"]))
        skills = [get_display_name(s) for s in mapper.extract_skills(clean)[:25]]
        snippet = " ".join(clean.split()[:150])
        q = f"Skills: {', '.join(skills)}. {snippet}".strip()
        res = recommend_jobs_from_query(
            query_text=q,
            student_skills=skills,
            query_summary={"track_or_role": "Resume", "skills_used": skills, "resume_used": "kaggle"},
            k=1,
            models_dir=models_dir,
        )
        top1 = res["jobs"][0]
        eval_rows.append({
            "id": row["ID"],
            "category": row["Category"],
            "is_it": int(row["is_it"]),
            "top1_match_pct": top1["match_pct"],
            "top1_semantic": top1["breakdown"]["semantic"],
            "top1_skill_overlap": top1["breakdown"]["skill_overlap"],
            "top1_title": top1["title"],
        })

    edf = pd.DataFrame(eval_rows)
    edf.to_csv(results_dir / "jobs_validation.csv", index=False)
    it_mean = edf[edf["is_it"] == 1]["top1_match_pct"].mean()
    non_mean = edf[edf["is_it"] == 0]["top1_match_pct"].mean()
    auc_match = roc_auc_score(edf["is_it"], edf["top1_match_pct"])
    auc_sem = roc_auc_score(edf["is_it"], edf["top1_semantic"])
    print(f"Held-out top-1 match_pct -> IT: {it_mean:.2f} | Unrelated: {non_mean:.2f}")
    print(f"Held-out ROC-AUC (top1_match_pct): {auc_match:.4f} | (top1_semantic): {auc_sem:.4f}")

    # Latency benchmark over 200 recommend calls (including query embedding)
    latencies_ms = []
    for i in range(200):
        prof = EVAL_PROFILES[i % len(EVAL_PROFILES)]
        q = f"{prof[1]}. Skills: {', '.join(prof[2])}. {prof[3]}"
        t0 = time.perf_counter()
        recommend_jobs_from_query(
            query_text=q,
            student_skills=prof[2],
            query_summary={"track_or_role": prof[1], "skills_used": prof[2], "resume_used": None},
            k=10,
            models_dir=models_dir,
        )
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
    print(f"Latency over 200 calls -> median: {np.median(latencies_ms):.2f} ms | p95: {np.percentile(latencies_ms, 95):.2f} ms")

    # Build 20 x 5 human evaluation sheet with empty rater1, rater2, rater3
    sheet_rows = []
    for p_idx, (p_name, track_title, skills, summary) in enumerate(EVAL_PROFILES, start=1):
        q = f"{track_title}. Skills: {', '.join(skills)}. {summary}"
        res = recommend_jobs_from_query(
            query_text=q,
            student_skills=skills,
            query_summary={"track_or_role": track_title, "skills_used": skills, "resume_used": None},
            k=5,
            models_dir=models_dir,
        )
        for rank, job in enumerate(res["jobs"], start=1):
            sheet_rows.append({
                "profile_id": p_idx,
                "profile_name": p_name,
                "target_track": track_title,
                "profile_skills": ", ".join(skills),
                "rank": rank,
                "job_id": job["job_id"],
                "job_title": job["title"],
                "company": job["company"],
                "experience_level": job.get("experience_level") or "",
                "match_pct": job["match_pct"],
                "rater1": "",
                "rater2": "",
                "rater3": "",
            })
    sheet_path = results_dir / "jobs_eval_sheet.csv"
    pd.DataFrame(sheet_rows).to_csv(sheet_path, index=False)
    print(f"Saved human evaluation sheet ({len(sheet_rows)} rows) to {sheet_path}")


if __name__ == "__main__":
    main()

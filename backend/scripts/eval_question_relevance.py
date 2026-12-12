"""Verify question relevance across 4 profiles and export CSVs for team review."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from modules.interview.questions import build_session_plan, generate_interview_question
from modules.resume.tracks import get_track_requirements
from modules.skills.mapper import get_skills_mapper

PROFILES = [
    {
        "profile": "MERN fresher",
        "role_title": "Full Stack Developer",
        "track_key": "full_stack_developer",
        "skills": ["React", "Node.js", "Express", "MongoDB", "JavaScript", "HTML", "CSS"],
        "missing": ["Docker", "TypeScript", "CI/CD"],
    },
    {
        "profile": "Python data analyst",
        "role_title": "Data Analyst",
        "track_key": "data_analyst",
        "skills": ["Python", "SQL", "Pandas", "Excel"],
        "missing": ["Power BI", "Tableau", "Statistics"],
    },
    {
        "profile": "Java backend",
        "role_title": "Backend Developer",
        "track_key": "backend_developer",
        "skills": ["Java", "Spring Boot", "SQL", "REST API", "Git"],
        "missing": ["Docker", "Redis", "Kubernetes"],
    },
    {
        "profile": "Non-IT profile",
        "role_title": "Mechanical Design Engineer",
        "track_key": "",
        "skills": ["CAD", "SolidWorks", "AutoCAD", "Thermodynamics"],
        "missing": ["ANSYS", "GD&T"],
    },
]


def main() -> int:
    tracks = get_track_requirements()
    mapper = get_skills_mapper()
    mapper.warm_up()

    rel_rows: list[list[object]] = []
    rev_rows: list[list[object]] = []

    for prof in PROFILES:
        tdata = tracks.get(prof["track_key"], {})
        role_core = [s.get("display_name") or s.get("name") for s in tdata.get("skills", [])[:15] if s.get("name")]
        role_core_low = {s.lower() for s in role_core}
        plan = build_session_plan(
            role_title=prof["role_title"],
            role_core_skills=role_core,
            student_skills=prof["skills"],
            missing_skills=prof["missing"],
            weak_topics=[],
            num_questions=5,
            interview_type="mixed",
        )
        asked: list[str] = []
        for idx, slot in enumerate(plan, start=1):
            q, src, _ = generate_interview_question(
                role_title=prof["role_title"],
                student_skills=prof["skills"],
                missing_skills=prof["missing"],
                interview_type="mixed",
                difficulty=1 if idx <= 2 else 2,
                asked_questions=asked,
                plan_slot=slot,
            )
            asked.append(q["text"])
            extracted = {s.lower() for s in mapper.extract_skills(q["text"])}
            tag_low = (q.get("skill_tag") or "").lower()
            is_tech = q.get("category") != "hr"
            matches_role = (
                bool(extracted & role_core_low)
                or (tag_low in role_core_low)
                or any(s.lower() in q["text"].lower() for s in (prof["skills"] + prof["missing"] + role_core))
            )
            rel_rows.append([
                prof["profile"],
                prof["role_title"],
                idx,
                q.get("category"),
                q.get("skill_tag"),
                src,
                is_tech,
                matches_role,
                q["text"],
                q.get("reason", ""),
            ])
            rev_rows.append([
                prof["profile"],
                q["text"],
                q.get("reason", ""),
                "",
            ])

    out_dir = REPO_ROOT / "docs" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    rel_path = out_dir / "question_relevance.csv"
    rev_path = out_dir / "question_review_sheet.csv"

    with rel_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["profile", "role_title", "q_num", "category", "skill_tag", "source", "is_technical", "matches_role_or_profile", "question", "reason"])
        w.writerows(rel_rows)

    with rev_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["profile", "question", "reason", "relevance_1_to_5"])
        w.writerows(rev_rows)

    tech_rows = [r for r in rel_rows if r[6]]
    matched_tech = [r for r in tech_rows if r[7]]
    print(f"Wrote {len(rel_rows)} questions to {rel_path}")
    print(f"Technical questions matching role/profile: {len(matched_tech)}/{len(tech_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

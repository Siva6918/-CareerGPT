"""Seed three realistic demo accounts (new, mid-way, strong) into careergpt_demo or careergpt_test."""

from __future__ import annotations

import io
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from reportlab.pdfgen import canvas

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("CAREERGPT_NO_LLM", "1")

from app import create_app
from app.extensions import get_db
from modules.auth.service import register_user
from modules.crs.service import recompute_and_store
from modules.jobs.service import recommend_jobs
from modules.mentor.service import get_next_recommendation
from modules.profile.service import upsert_profile
from modules.resume.service import analyze_and_save_resume
from modules.skillgap.service import analyze_skill_gap

ALLOWED_DEMO_DBS = {"careergpt_demo", "careergpt_test"}


def _make_pdf(lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 750
    for line in lines:
        c.drawString(72, y, line)
        y -= 20
    c.save()
    return buf.getvalue()


def main() -> None:
    target_db = os.getenv("MONGODB_DB", "careergpt_demo").strip() or "careergpt_demo"
    if target_db not in ALLOWED_DEMO_DBS:
        raise SystemExit(
            f"Refusing to run seed_demo.py against '{target_db}'. "
            f"Set MONGODB_DB to one of {sorted(ALLOWED_DEMO_DBS)}."
        )

    app = create_app({"MONGODB_DB": target_db})
    with app.app_context():
        db = get_db()
        if db is None:
            raise SystemExit("Database unavailable. Check MONGODB_URI in backend/.env.")

        demo_specs = [
            ("Demo New", "new@careergpt.demo", "DemoPass123!", "new"),
            ("Demo Mid", "mid@careergpt.demo", "DemoPass123!", "mid"),
            ("Demo Strong", "strong@careergpt.demo", "DemoPass123!", "strong"),
        ]

        for name, email, pw, tier in demo_specs:
            existing = db["users"].find_one({"email": email})
            if existing:
                print(f"Skipping {email} (already exists)")
                continue

            reg = register_user(name=name, email=email, password=pw)
            uid = reg["user"]["id"]

            if tier == "new":
                upsert_profile(
                    uid,
                    {
                        "cgpa": 7.2,
                        "branch": "CSE",
                        "backlogs": 1,
                        "internships": 0,
                        "target_role_soc": "15-1252.00",
                        "target_role_title": "Software Developers",
                        "consent_camera_mic": True,
                    },
                )
                get_next_recommendation(uid, db)
                print(f"Seeded {email} (tier=new)")
                continue

            is_strong = tier == "strong"
            upsert_profile(
                uid,
                {
                    "cgpa": 9.1 if is_strong else 7.8,
                    "branch": "CSE",
                    "backlogs": 0,
                    "internships": 2 if is_strong else 1,
                    "target_role_soc": "15-1252.00",
                    "target_role_title": "Software Developers",
                    "consent_camera_mic": True,
                },
            )
            pdf = _make_pdf(
                [
                    f"{name} - Full Stack Developer",
                    "Skills: Python, React, TypeScript, Node.js, PostgreSQL, Docker, Git, AWS, Kubernetes, Redis"
                    if is_strong
                    else "Skills: Python, HTML, CSS, JavaScript, SQL",
                    "Projects: Built microservices API reducing p95 latency by 40% across 10k requests/day",
                    f"Education: B.Tech CSE RGMCET CGPA {9.1 if is_strong else 7.8}",
                ]
            )
            res = analyze_and_save_resume(uid, pdf, f"{tier}_resume.pdf", track="full-stack")
            recommend_jobs(uid, resume_id=res["resume_id"], k=5)
            analyze_skill_gap(uid, track="full-stack", weeks=4, hours_per_week=10)

            now_iso = datetime.now(timezone.utc).isoformat()
            db["users"].update_one(
                {"id": uid},
                {
                    "$set": {
                        "latest_scores.interview": {
                            "answer_quality": 86.0 if is_strong else 62.0,
                            "dimension_means": (
                                {"correctness": 8.6, "completeness": 8.4, "relevance": 8.8, "clarity": 8.6}
                                if is_strong
                                else {"correctness": 6.5, "completeness": 4.8, "relevance": 7.0, "clarity": 6.5}
                            ),
                            "composure": 88.0 if is_strong else 68.0,
                            "at": now_iso,
                        }
                    }
                },
            )
            recompute_and_store(uid, db)
            get_next_recommendation(uid, db)
            print(f"Seeded {email} (tier={tier})")


if __name__ == "__main__":
    main()

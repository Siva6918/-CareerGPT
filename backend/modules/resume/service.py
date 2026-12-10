"""Mock Resume ATS service (Step 2)."""

from __future__ import annotations

from typing import Any


def analyze_resume_mock(filename: str, target_role_soc: str | None, jd_text: str | None) -> dict[str, Any]:
    _ = (filename, target_role_soc, jd_text)
    return {
        "mock": True,
        "resume_id": "res_mock_001",
        "ats_score": 76,
        "matched_keywords": ["Python", "React", "REST API", "SQL", "Git"],
        "missing_keywords": ["Docker", "Unit Testing", "CI/CD"],
        "sections": {
            "skills": ["Python", "JavaScript", "React", "Flask", "MongoDB"],
            "education": ["B.Tech CSE, RGMCET (2022-2026)"],
            "projects": ["CareerGPT Platform", "Campus Event Portal"],
            "experience": ["Software Intern - Web Apps"],
        },
        "extracted_skills": ["Python", "JavaScript", "React", "Flask", "MongoDB", "SQL", "Git"],
        "tips": [
            "Quantify project outcomes with latency or accuracy metrics.",
            "Add Docker and automated testing keywords if you have used them.",
        ],
    }

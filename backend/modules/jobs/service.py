"""Mock Job Recommender service (Step 2)."""

from __future__ import annotations

from typing import Any


def recommend_jobs_mock(resume_id: str, k: int = 10) -> dict[str, Any]:
    _ = resume_id
    sample_jobs = [
        {
            "job_id": "job_001",
            "title": "Junior Full-Stack Developer",
            "company": "FinStack Systems",
            "location": "Hyderabad, India",
            "match_pct": 88,
            "key_skills": ["React", "Python", "REST APIs", "MongoDB"],
            "snippet": "Build responsive web interfaces and Flask microservices for fintech workflows.",
        },
        {
            "job_id": "job_002",
            "title": "Backend Python Engineer (Intern/Grad)",
            "company": "CloudScale Labs",
            "location": "Bengaluru, India",
            "match_pct": 82,
            "key_skills": ["Python", "Flask", "SQL", "Git"],
            "snippet": "Design clean REST APIs, database schemas, and automated pytest suites.",
        },
        {
            "job_id": "job_003",
            "title": "Frontend React Developer",
            "company": "PixelForge Digital",
            "location": "Remote, India",
            "match_pct": 79,
            "key_skills": ["React", "JavaScript", "Tailwind CSS", "Socket.IO"],
            "snippet": "Craft accessible, responsive dashboards and real-time data visualizations.",
        },
        {
            "job_id": "job_004",
            "title": "Associate Software Engineer",
            "company": "Deccan TechWorks",
            "location": "Chennai, India",
            "match_pct": 75,
            "key_skills": ["Python", "SQL", "Docker", "CI/CD"],
            "snippet": "Work with agile product teams to ship reliable cloud-native services.",
        },
    ]
    return {"mock": True, "jobs": sample_jobs[:k]}

"""Mock Skill Gap & Roadmap service (Step 2)."""

from __future__ import annotations

from typing import Any


def analyze_skillgap_mock(resume_id: str, target_role_soc: str, weeks: int = 4) -> dict[str, Any]:
    _ = (resume_id, target_role_soc)
    roadmap = [
        {
            "week": 1,
            "focus": "Containerization & Environment Parity",
            "tasks": ["Dockerize Flask + React app", "Write multi-stage Dockerfile"],
            "resources": [{"title": "Docker Getting Started", "url": "https://docs.docker.com/get-started/"}],
        },
        {
            "week": 2,
            "focus": "Automated Testing & API Contracts",
            "tasks": ["Add pytest coverage for edge cases", "Set up GitHub Actions CI"],
            "resources": [{"title": "Pytest Documentation", "url": "https://docs.pytest.org/"}],
        },
        {
            "week": 3,
            "focus": "System Design & Caching Basics",
            "tasks": ["Design rate limiting & pagination", "Benchmark MongoDB indexes"],
            "resources": [{"title": "System Design Primer", "url": "https://github.com/donnemartin/system-design-primer"}],
        },
        {
            "week": 4,
            "focus": "Mock Interviews & Portfolio Polish",
            "tasks": ["Complete 2 timed mock interviews", "Update resume with metrics"],
            "resources": [{"title": "Tech Interview Handbook", "url": "https://www.techinterviewhandbook.org/"}],
        },
    ]
    return {
        "mock": True,
        "covered_skills": ["Python", "React", "SQL", "Git"],
        "missing_skills": [
            {"name": "System Design Basics", "importance": 4.5},
            {"name": "Docker & Containers", "importance": 4.1},
            {"name": "Automated Testing (CI/CD)", "importance": 3.9},
        ],
        "gap_ratio": 0.32,
        "roadmap": roadmap[:weeks],
    }

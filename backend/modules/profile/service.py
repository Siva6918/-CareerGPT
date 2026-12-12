"""Profile & Living Portfolio service."""

from __future__ import annotations

import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

from werkzeug.utils import secure_filename

from app.extensions import get_db
from integrations import PLATFORM_FETCHERS

SIX_HOURS_SEC = 6 * 3600
FIVE_MIN_SEC = 5 * 60

DEFAULT_VISIBILITY = {
    "about": True,
    "education": True,
    "coding": True,
    "projects": True,
    "experience": True,
    "certificates": True,
    "skills": True,
    "achievements": True,
}

ALLOWED_SECTIONS = {
    "header",
    "about",
    "education",
    "projects",
    "experience",
    "certificates",
    "skills",
    "achievements",
    "aptitude",
    "coding_manual",
}


def default_portfolio(user_doc: dict[str, Any], profile_doc: dict[str, Any] | None) -> dict[str, Any]:
    prof = profile_doc or {}
    return {
        "is_public": False,
        "is_sample": False,
        "public_sections": dict(DEFAULT_VISIBILITY),
        "header": {
            "name": user_doc.get("name", ""),
            "headline": f"B.Tech {prof.get('branch', 'CSE')} | {prof.get('target_role_title', 'Software Developer')}",
            "location": "Nandyal, India",
            "open_to_internships": True,
            "tagline": "Building reliable software, one commit at a time.",
            "avatar_url": "",
            "cover_url": "",
            "links": {
                "github": "",
                "linkedin": "",
                "leetcode": "",
                "codeforces": "",
                "website": "",
                "email": user_doc.get("email", ""),
            },
        },
        "about": {
            "bio": "",
            "interests": [],
            "languages": ["English", "Telugu"],
        },
        "education": {
            "btech": {
                "college": "RGMCET, Nandyal",
                "branch": prof.get("branch", "CSE"),
                "cgpa": prof.get("cgpa", 0),
                "backlogs": prof.get("backlogs", 0),
                "sgpa_history": [],
            },
            "inter_pct": None,
            "tenth_pct": None,
        },
        "projects": [],
        "experience": [],
        "certificates": [],
        "skills": {
            "Languages": [],
            "Frontend": [],
            "Backend": [],
            "Databases": [],
            "AI/ML": [],
            "Tools": [],
        },
        "achievements": [],
        "aptitude": [],
        "coding_manual": {
            "codechef": {"username": "", "rating": None, "solved": None},
            "geeksforgeeks": {"username": "", "rating": None, "solved": None},
            "hackerrank": {"username": "", "rating": None, "solved": None},
        },
    }


def compute_completeness(portfolio: dict[str, Any], coding_stats: dict[str, Any]) -> dict[str, Any]:
    checks = [
        ("Add a short bio in About", bool((portfolio.get("about") or {}).get("bio"))),
        ("Add your semester SGPA or 10th/12th marks", bool((portfolio.get("education") or {}).get("inter_pct"))),
        ("Connect LeetCode to unlock DSA insights", bool(coding_stats.get("leetcode"))),
        ("Connect GitHub to showcase repositories", bool(coding_stats.get("github"))),
        ("Add at least 1 project", len(portfolio.get("projects") or []) >= 1),
        ("Add at least 3 skills", sum(len(v) for v in (portfolio.get("skills") or {}).values()) >= 3),
        ("Add a certificate or achievement", len(portfolio.get("certificates") or []) + len(portfolio.get("achievements") or []) >= 1),
        ("Claim a public username", bool(portfolio.get("username"))),
    ]
    passed = sum(1 for _, ok in checks if ok)
    pct = round((passed / len(checks)) * 100)
    suggestions = [msg for msg, ok in checks if not ok][:3]
    return {"score": pct, "suggestions": suggestions}


def get_full_portfolio(user_id: str) -> dict[str, Any] | None:
    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")

    user_doc = db["users"].find_one({"id": user_id}, {"_id": 0, "password_hash": 0})
    if not user_doc:
        return None
    profile_doc = db["profiles"].find_one({"user_id": user_id}, {"_id": 0, "user_id": 0})
    portfolio_doc = db["portfolios"].find_one({"user_id": user_id}, {"_id": 0, "user_id": 0})

    if not portfolio_doc:
        portfolio_doc = default_portfolio(user_doc, profile_doc)
        to_save = {k: v for k, v in portfolio_doc.items() if k != "username" or v}
        db["portfolios"].update_one(
            {"user_id": user_id},
            {"$set": {"user_id": user_id, **to_save}},
            upsert=True,
        )
        portfolio_doc.setdefault("username", None)

    coding_cursor = db["coding_stats"].find({"user_id": user_id}, {"_id": 0, "user_id": 0})
    coding_stats = {row["platform"]: row for row in coding_cursor}
    completeness = compute_completeness(portfolio_doc, coding_stats)
    return {
        "user": user_doc,
        "profile": profile_doc,
        "portfolio": portfolio_doc,
        "coding_stats": coding_stats,
        "completeness": completeness,
    }


def update_section(user_id: str, section: str, data: Any) -> dict[str, Any]:
    if section not in ALLOWED_SECTIONS:
        raise ValueError(f"Unsupported section '{section}'")
    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")

    # Ensure portfolio exists first
    current = get_full_portfolio(user_id)
    if current is None:
        raise ValueError("User not found")

    db["portfolios"].update_one({"user_id": user_id}, {"$set": {section: data}}, upsert=True)

    # Keep single source of truth for CRS academic fields
    if section == "education" and isinstance(data, dict):
        btech = data.get("btech") or {}
        sync_fields: dict[str, Any] = {}
        if "cgpa" in btech and btech["cgpa"] is not None:
            sync_fields["cgpa"] = float(btech["cgpa"])
        if "backlogs" in btech and btech["backlogs"] is not None:
            sync_fields["backlogs"] = int(btech["backlogs"])
        if "branch" in btech and btech["branch"]:
            sync_fields["branch"] = str(btech["branch"])
        if sync_fields:
            db["profiles"].update_one({"user_id": user_id}, {"$set": sync_fields}, upsert=True)

    if section == "experience" and isinstance(data, list):
        db["profiles"].update_one(
            {"user_id": user_id},
            {"$set": {"internships": len(data)}},
            upsert=True,
        )

    return get_full_portfolio(user_id)


def update_visibility(
    user_id: str,
    username: str | None,
    is_public: bool,
    public_sections: dict[str, bool],
) -> dict[str, Any]:
    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")

    updates: dict[str, Any] = {
        "is_public": bool(is_public),
        "public_sections": {**DEFAULT_VISIBILITY, **public_sections},
    }

    if username is not None:
        uname = username.strip().lower()
        if not re.fullmatch(r"[a-z0-9_-]{3,20}", uname):
            raise ValueError("USERNAME_INVALID")
        existing = db["portfolios"].find_one({"username": uname}, {"_id": 0, "user_id": 1})
        if existing and existing.get("user_id") != user_id:
            raise ValueError("USERNAME_TAKEN")
        updates["username"] = uname

    db["portfolios"].update_one({"user_id": user_id}, {"$set": updates}, upsert=True)
    return get_full_portfolio(user_id)


def get_public_portfolio(username: str) -> dict[str, Any] | None:
    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")

    uname = username.strip().lower()
    doc = db["portfolios"].find_one({"username": uname, "is_public": True}, {"_id": 0})
    if not doc:
        return None

    user_id = doc["user_id"]
    vis = {**DEFAULT_VISIBILITY, **(doc.get("public_sections") or {})}
    result: dict[str, Any] = {
        "username": doc.get("username"),
        "is_sample": bool(doc.get("is_sample")),
        "header": doc.get("header"),
        "public_sections": vis,
    }
    for sec in ("about", "education", "projects", "experience", "certificates", "skills", "achievements"):
        if vis.get(sec):
            result[sec] = doc.get(sec)

    if vis.get("coding"):
        coding_cursor = db["coding_stats"].find({"user_id": user_id}, {"_id": 0, "user_id": 0})
        result["coding_stats"] = {row["platform"]: row for row in coding_cursor}
        result["aptitude"] = doc.get("aptitude") or []
        result["coding_manual"] = doc.get("coding_manual") or {}

    return result


def save_uploaded_file(user_id: str, file_storage, kind: str) -> str:
    ext = Path(file_storage.filename or "").suffix.lower()
    allowed = {".png", ".jpg", ".jpeg", ".webp", ".pdf"} if kind == "certificate" else {".png", ".jpg", ".jpeg", ".webp"}
    if ext not in allowed:
        raise ValueError(f"Unsupported file type '{ext}' for {kind}")

    uploads_root = Path(__file__).resolve().parents[2] / "uploads" / user_id
    uploads_root.mkdir(parents=True, exist_ok=True)
    safe = secure_filename(f"{kind}_{uuid.uuid4().hex[:8]}{ext}")
    dest = uploads_root / safe
    file_storage.save(dest)
    return f"/api/profile/uploads/{user_id}/{safe}"


def connect_coding_platform(user_id: str, platform: str, username: str) -> dict[str, Any]:
    plat = platform.strip().lower()
    if plat not in PLATFORM_FETCHERS:
        raise ValueError(f"Unsupported platform '{plat}'")
    handle = username.strip()
    if not handle:
        raise ValueError("Username is required")

    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")

    db["coding_stats"].update_one(
        {"user_id": user_id, "platform": plat},
        {"$set": {"user_id": user_id, "platform": plat, "username": handle}},
        upsert=True,
    )
    return sync_coding_platform(user_id, plat, force=True)


def sync_coding_platform(user_id: str, platform: str, force: bool = False) -> dict[str, Any]:
    plat = platform.strip().lower()
    if plat not in PLATFORM_FETCHERS:
        raise ValueError(f"Unsupported platform '{plat}'")

    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")

    existing = db["coding_stats"].find_one({"user_id": user_id, "platform": plat}, {"_id": 0, "user_id": 0})
    if not existing or not existing.get("username"):
        raise ValueError(f"Connect {plat} username first")

    now = int(time.time())
    last_synced = int(existing.get("last_synced_ts") or 0)
    if force and last_synced and (now - last_synced < FIVE_MIN_SEC) and existing.get("stats"):
        return {**existing, "stale": False, "note": "Refresh limited to once every 5 minutes."}
    if not force and last_synced and (now - last_synced < SIX_HOURS_SEC) and existing.get("stats"):
        return {**existing, "stale": False}

    fetcher = PLATFORM_FETCHERS[plat]
    try:
        stats = fetcher(existing["username"])
        record = {
            "user_id": user_id,
            "platform": plat,
            "username": existing["username"],
            "stats": stats,
            "last_synced_ts": now,
            "stale": False,
            "note": None,
        }
        db["coding_stats"].update_one(
            {"user_id": user_id, "platform": plat},
            {"$set": record},
            upsert=True,
        )
        return {k: v for k, v in record.items() if k != "user_id"}
    except Exception as exc:
        if existing.get("stats"):
            return {
                **existing,
                "stale": True,
                "note": f"Couldn't refresh ({exc}); showing saved data.",
            }
        raise RuntimeError(f"Failed to fetch {plat} stats: {exc}") from exc


def get_coding_stats(user_id: str) -> dict[str, Any]:
    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")
    cursor = db["coding_stats"].find({"user_id": user_id}, {"_id": 0, "user_id": 0})
    return {row["platform"]: row for row in cursor}


def seed_sample_portfolio(user_id: str) -> dict[str, Any]:
    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")

    user_doc = db["users"].find_one({"id": user_id}, {"_id": 0, "password_hash": 0})
    if not user_doc:
        raise ValueError("User not found")

    sample_username = f"siva_{user_id[:6].lower()}"
    sample_portfolio = {
        "user_id": user_id,
        "username": sample_username,
        "is_public": True,
        "is_sample": True,
        "public_sections": dict(DEFAULT_VISIBILITY),
        "header": {
            "name": user_doc.get("name") or "Vasantha Venkata Siva Reddy",
            "headline": "B.Tech CSE | Full Stack & Applied ML | RGMCET",
            "location": "Nandyal, Andhra Pradesh",
            "open_to_internships": True,
            "tagline": "Shipping practical developer tools & clean APIs.",
            "avatar_url": "",
            "cover_url": "",
            "links": {
                "github": "https://github.com/Siva6918",
                "linkedin": "https://linkedin.com/in/siva-reddy",
                "leetcode": "https://leetcode.com/u/siva_demo",
                "codeforces": "https://codeforces.com/profile/siva_cf",
                "website": "https://careergpt.dev",
                "email": user_doc.get("email", ""),
            },
        },
        "about": {
            "bio": "Final-year CSE student at RGMCET focused on Python/Flask backends, React interfaces, and applied ML pipelines for student placement readiness.",
            "interests": ["Backend Systems", "Applied NLP", "Competitive Programming"],
            "languages": ["English", "Telugu", "Hindi"],
        },
        "education": {
            "btech": {
                "college": "RGM College of Engineering and Technology, Nandyal",
                "branch": "CSE",
                "cgpa": 8.64,
                "backlogs": 0,
                "sgpa_history": [
                    {"sem": "Sem 1", "sgpa": 8.2},
                    {"sem": "Sem 2", "sgpa": 8.4},
                    {"sem": "Sem 3", "sgpa": 8.7},
                    {"sem": "Sem 4", "sgpa": 8.6},
                    {"sem": "Sem 5", "sgpa": 8.9},
                    {"sem": "Sem 6", "sgpa": 9.0},
                ],
            },
            "inter_pct": 94.2,
            "tenth_pct": 96.0,
        },
        "projects": [
            {
                "id": "proj-1",
                "title": "CareerGPT Placement Platform",
                "description": "Full-stack career readiness platform combining ATS parsing, adaptive Gemini mock interviews, O*NET skill gaps, and semantic job matching.",
                "tags": ["React", "Flask", "MongoDB", "O*NET", "Gemini"],
                "github_url": "https://github.com/Siva6918/-CareerGPT",
                "live_url": "",
                "pinned": True,
            },
            {
                "id": "proj-2",
                "title": "Campus Bus Live Tracker",
                "description": "Real-time Socket.IO route tracker for 14 college buses with ETA notifications.",
                "tags": ["Node.js", "Socket.IO", "Leaflet"],
                "github_url": "https://github.com/Siva6918",
                "live_url": "",
                "pinned": False,
            },
        ],
        "experience": [
            {
                "id": "exp-1",
                "role": "Backend Engineering Intern",
                "company": "FinStack Systems",
                "dates": "May 2025 - Jul 2025",
                "bullets": [
                    "Built REST endpoints in Flask with Pydantic validation and MongoDB indexes.",
                    "Reduced P95 query latency by 34% across student analytics dashboards.",
                ],
            }
        ],
        "certificates": [
            {
                "id": "cert-1",
                "title": "AWS Academy Cloud Foundations",
                "issuer": "Amazon Web Services",
                "date": "2025-08",
                "credential_url": "https://aws.amazon.com/training/",
                "file_url": "",
            },
            {
                "id": "cert-2",
                "title": "Python for Data Science & ML",
                "issuer": "NPTEL / IIT Madras",
                "date": "2025-04",
                "credential_url": "https://nptel.ac.in/",
                "file_url": "",
            },
            {
                "id": "cert-3",
                "title": "MongoDB Node/Python Developer Path",
                "issuer": "MongoDB University",
                "date": "2025-11",
                "credential_url": "https://learn.mongodb.com/",
                "file_url": "",
            },
        ],
        "skills": {
            "Languages": [{"name": "Python", "from_resume": True}, {"name": "JavaScript", "from_resume": True}, {"name": "C++", "from_resume": False}],
            "Frontend": [{"name": "React", "from_resume": True}, {"name": "Tailwind CSS", "from_resume": False}],
            "Backend": [{"name": "Flask", "from_resume": True}, {"name": "REST APIs", "from_resume": True}],
            "Databases": [{"name": "MongoDB", "from_resume": True}, {"name": "PostgreSQL", "from_resume": False}],
            "AI/ML": [{"name": "Scikit-learn", "from_resume": False}, {"name": "Sentence-BERT", "from_resume": False}],
            "Tools": [{"name": "Git", "from_resume": True}, {"name": "Docker", "from_resume": False}],
        },
        "achievements": [
            "Top 5% in RGMCET CodeSprint 2025 (180+ participants)",
            "Solved 310+ DSA problems across LeetCode and Codeforces",
        ],
        "aptitude": [
            {"name": "TCS NQT Mock #1", "score": 78, "date": "2026-10-12"},
            {"name": "Infosys SP Mock", "score": 84, "date": "2026-11-04"},
            {"name": "AMCAT Quant & Logic", "score": 88, "date": "2026-11-22"},
        ],
        "coding_manual": {
            "codechef": {"username": "siva_cc", "rating": 1642, "solved": 95},
            "geeksforgeeks": {"username": "siva_gfg", "rating": None, "solved": 140},
            "hackerrank": {"username": "siva_hr", "rating": None, "solved": 65},
        },
    }

    db["portfolios"].update_one({"user_id": user_id}, {"$set": sample_portfolio}, upsert=True)
    db["profiles"].update_one(
        {"user_id": user_id},
        {"$set": {"cgpa": 8.64, "backlogs": 0, "internships": 1, "branch": "CSE"}},
        upsert=True,
    )

    now = int(time.time())
    sample_coding = [
        {
            "user_id": user_id,
            "platform": "leetcode",
            "username": "siva_demo",
            "last_synced_ts": now,
            "stale": False,
            "note": "Sample seeded data",
            "stats": {
                "platform": "leetcode",
                "username": "siva_demo",
                "official_api": False,
                "total_solved": 248,
                "easy": 102,
                "medium": 118,
                "hard": 28,
                "contest_rating": 1684.5,
                "global_rank": 74210,
                "badges": ["50 Days Badge", "100 Days Badge"],
                "topics": [
                    {"topic": "Arrays", "count": 64},
                    {"topic": "Strings", "count": 42},
                    {"topic": "Trees", "count": 35},
                    {"topic": "DP", "count": 29},
                    {"topic": "Graphs", "count": 24},
                ],
                "contest_history": [
                    {"contest": "Weekly 412", "rating": 1520},
                    {"contest": "Weekly 418", "rating": 1595},
                    {"contest": "Biweekly 141", "rating": 1640},
                    {"contest": "Weekly 425", "rating": 1684.5},
                ],
            },
        },
        {
            "user_id": user_id,
            "platform": "codeforces",
            "username": "siva_cf",
            "last_synced_ts": now,
            "stale": False,
            "note": "Sample seeded data",
            "stats": {
                "platform": "codeforces",
                "username": "siva_cf",
                "official_api": True,
                "rating": 1348,
                "max_rating": 1412,
                "rank": "pupil",
                "max_rank": "specialist",
                "solved_count": 96,
                "rating_history": [
                    {"contest": "Div. 3 #960", "rating": 1180},
                    {"contest": "Div. 3 #972", "rating": 1290},
                    {"contest": "Div. 2 #981", "rating": 1412},
                    {"contest": "Div. 2 #990", "rating": 1348},
                ],
            },
        },
        {
            "user_id": user_id,
            "platform": "github",
            "username": "Siva6918",
            "last_synced_ts": now,
            "stale": False,
            "note": "Sample seeded data",
            "stats": {
                "platform": "github",
                "username": "Siva6918",
                "official_api": True,
                "public_repos": 18,
                "followers": 24,
                "total_stars": 37,
                "top_languages": [
                    {"name": "Python", "count": 9},
                    {"name": "JavaScript", "count": 6},
                    {"name": "C++", "count": 3},
                ],
                "pinned_repos": [
                    {"name": "-CareerGPT", "description": "AI placement readiness platform", "stars": 19, "language": "Python", "url": "https://github.com/Siva6918/-CareerGPT"},
                    {"name": "campus-bus-tracker", "description": "Live Socket.IO bus tracker", "stars": 11, "language": "JavaScript", "url": "https://github.com/Siva6918"},
                ],
            },
        },
    ]
    for row in sample_coding:
        db["coding_stats"].update_one(
            {"user_id": user_id, "platform": row["platform"]},
            {"$set": row},
            upsert=True,
        )

    return get_full_portfolio(user_id)

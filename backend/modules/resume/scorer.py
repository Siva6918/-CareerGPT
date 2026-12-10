"""ATS compatibility scoring, target resolution, and rule-based tips."""

from __future__ import annotations

import re
from typing import Any

import numpy as np

from modules.resume.config import (
    ATS_WEIGHTS,
    CORE_TECH_CATEGORIES,
    MAX_REQUIRED_TECH_SKILLS,
    PREVIEW_CHARS,
    SEMANTIC_SIM_HIGH,
    SEMANTIC_SIM_LOW,
    WEAK_PHRASES,
)
from modules.resume.tracks import get_track_requirements
from modules.skills.mapper import get_display_name, get_role_requirements, get_skills_mapper

ONET_TECH_ALIASES = {
    "oracle java": "Java",
    "amazon web services aws software": "Amazon Web Services",
    "cascading style sheets css": "Cascading Style Sheets CSS",
    "github": "Git",
    "gitlab": "Git",
    "microsoft sql server": "SQL",
    "oracle pl/sql": "SQL",
    "structured query language sql": "SQL",
    "python": "Python",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "react": "React",
    "node.js": "Node.js",
    "mongodb": "MongoDB",
    "postgresql": "PostgreSQL",
    "mysql": "MySQL",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "c++": "C++",
    "c#": "C#",
    "linux": "Linux",
    "bash": "Linux",
    "html": "HTML",
    "django": "Django",
    "flask": "Flask",
}


def _chunk_words(text: str, chunk_size: int = 200, max_chunks: int = 20) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks = [" ".join(words[i : i + chunk_size]) for i in range(0, len(words), chunk_size)]
    return chunks[:max_chunks]


def compute_semantic_similarity(resume_text: str, target_text: str, models_dir: str | None = None) -> float:
    """Mean-pooled chunk cosine similarity between resume and role/JD text."""
    mapper = get_skills_mapper(models_dir)
    chunks = _chunk_words(resume_text)
    if not chunks or not target_text.strip():
        return 0.0
    res_vecs = mapper.encode_texts(chunks)
    mean_vec = np.mean(res_vecs, axis=0)
    norm = float(np.linalg.norm(mean_vec))
    if norm > 0:
        mean_vec = mean_vec / norm
    tgt_vec = mapper.encode_texts([target_text[:2500]])[0]
    return float(np.dot(mean_vec, tgt_vec))


def _select_role_tech_skills(hot_tech: list[dict[str, Any]], all_tech: list[dict[str, Any]], limit: int) -> list[str]:
    """Select up to `limit` technology skills without alphabetical bias."""
    buckets: dict[str, list[str]] = {cat: [] for cat in CORE_TECH_CATEGORIES}
    other_hot: list[str] = []

    def canonicalize(raw_name: str) -> str:
        low = raw_name.strip().lower()
        return ONET_TECH_ALIASES.get(low, raw_name.strip())

    # Prefer hot technologies grouped by core engineering categories (round-robin)
    for ts in hot_tech:
        name = canonicalize(ts.get("name", ""))
        cat = ts.get("category", "")
        if not name:
            continue
        if cat in buckets:
            if name not in buckets[cat]:
                buckets[cat].append(name)
        elif name not in other_hot:
            other_hot.append(name)

    selected: list[str] = []
    seen: set[str] = set()
    # Round-robin across core categories so no single category/letter dominates
    max_len = max((len(v) for v in buckets.values()), default=0)
    for idx in range(max_len):
        for cat in CORE_TECH_CATEGORIES:
            lst = buckets[cat]
            if idx < len(lst):
                item = lst[idx]
                if item.lower() not in seen:
                    seen.add(item.lower())
                    selected.append(item)
                    if len(selected) >= limit:
                        return selected

    for item in other_hot:
        if item.lower() not in seen:
            seen.add(item.lower())
            selected.append(item)
            if len(selected) >= limit:
                return selected

    for ts in all_tech:
        name = canonicalize(ts.get("name", ""))
        if name and name.lower() not in seen:
            seen.add(name.lower())
            selected.append(name)
            if len(selected) >= limit:
                return selected

    return selected


def build_role_target(soc_code: str, db: Any, models_dir: str | None = None) -> dict[str, Any] | None:
    reqs_map = get_role_requirements(models_dir)
    role_req = reqs_map.get(soc_code)
    role_doc = (
        db["onet_roles"].find_one(
            {"soc_code": soc_code},
            {"_id": 0, "title": 1, "description": 1, "skills": 1, "tech_skills": 1},
        )
        if db is not None
        else None
    )

    if not role_req and not role_doc:
        return None

    title = (role_req or {}).get("title") or (role_doc or {}).get("title") or soc_code
    desc = (role_doc or {}).get("description") or title

    # General O*NET skills are excluded from skill_coverage and reported as soft_skills_mentioned
    general_skills = [
        sk["name"]
        for sk in (role_req or role_doc or {}).get("skills", [])
        if float(sk.get("importance") or 0) >= 3.0
    ]

    hot_tech = (role_req or {}).get("hot_tech") or [
        t for t in (role_doc or {}).get("tech_skills", []) if t.get("hot_technology")
    ]
    all_tech = (role_doc or {}).get("tech_skills", [])
    tech_names = _select_role_tech_skills(hot_tech, all_tech, limit=MAX_REQUIRED_TECH_SKILLS)

    required = [{"name": name, "importance": 3.5, "type": "technology"} for name in tech_names]

    return {
        "mode": "role",
        "label": title,
        "target_role_soc": soc_code,
        "target_text": f"{title}. {desc}",
        "required_skills": required,
        "general_skills": general_skills,
        "n_postings": None,
        "source_note": "O*NET 31.0 technology skills",
    }


def build_track_target(track_id: str, models_dir: str | None = None) -> dict[str, Any] | None:
    clean_id = track_id.replace("track:", "").strip()
    tracks = get_track_requirements(models_dir)
    trk = tracks.get(clean_id)
    if not trk:
        return None
    required = [
        {
            "name": s["name"],
            "display_name": s.get("display_name") or get_display_name(s["name"]),
            "importance": float(s["share"]),
            "share": float(s["share"]),
            "type": "track",
        }
        for s in trk.get("skills", [])
    ]
    return {
        "mode": "track",
        "label": trk["track"],
        "target_role_soc": f"track:{clean_id}",
        "target_text": f"{trk['track']}. {trk['description']}",
        "required_skills": required,
        "general_skills": [],
        "n_postings": trk.get("n_postings", 0),
        "source_note": trk.get("source_note", "LinkedIn job postings 2023-24 sample"),
    }


def build_jd_target(jd_text: str, models_dir: str | None = None) -> dict[str, Any]:
    mapper = get_skills_mapper(models_dir)
    extracted = mapper.extract_skills(jd_text)
    jd_lower = jd_text.lower()
    required = []
    for sk in extracted[:MAX_REQUIRED_TECH_SKILLS]:
        cnt = len(re.findall(re.escape(sk.lower()), jd_lower))
        weight = float(min(3, max(1, cnt)))
        required.append({
            "name": sk,
            "display_name": get_display_name(sk),
            "importance": weight,
            "share": None,
            "type": "jd",
        })
    return {
        "mode": "jd",
        "label": "Custom Job Description",
        "target_role_soc": None,
        "target_text": jd_text,
        "required_skills": required,
        "general_skills": [],
        "n_postings": None,
        "source_note": None,
    }


def score_resume(
    parsed: dict[str, Any],
    target: dict[str, Any],
    models_dir: str | None = None,
) -> dict[str, Any]:
    mapper = get_skills_mapper(models_dir)
    text = parsed["text"]
    sections = parsed["sections"]
    signals = parsed["signals"]
    stats = parsed["stats"]

    resume_skills = mapper.extract_skills(text)
    resume_skills_lower = {s.lower() for s in resume_skills}

    skills_by_section: dict[str, list[str]] = {}
    for sec_name, sec_txt in sections.items():
        found = mapper.extract_skills(sec_txt)
        if found:
            skills_by_section[sec_name] = found

    general_set = {g.lower() for g in target.get("general_skills", [])}
    soft_skills_mentioned = [get_display_name(s) for s in resume_skills if s.lower() in general_set]

    required = target["required_skills"]
    matched = [r.get("display_name") or get_display_name(r["name"]) for r in required if r["name"].lower() in resume_skills_lower]
    missing = sorted(
        [
            {
                "name": r.get("display_name") or get_display_name(r["name"]),
                "canonical": r["name"],
                "importance": round(float(r["importance"]), 4),
                "share": r.get("share"),
                "type": r.get("type", "technology"),
            }
            for r in required
            if r["name"].lower() not in resume_skills_lower
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )[:15]
    req_names_lower = {r["name"].lower() for r in required}
    extra = [
        get_display_name(s)
        for s in resume_skills
        if s.lower() not in req_names_lower and s.lower() not in general_set
    ]

    total_imp = sum(r["importance"] for r in required)
    matched_imp = sum(r["importance"] for r in required if r["name"].lower() in resume_skills_lower)
    skill_cov = (matched_imp / total_imp) * 100.0 if total_imp > 0 else (70.0 if resume_skills else 20.0)

    raw_sim = compute_semantic_similarity(text, target["target_text"], models_dir)
    denom = max(1e-6, SEMANTIC_SIM_HIGH - SEMANTIC_SIM_LOW)
    sem_score = float(np.clip(((raw_sim - SEMANTIC_SIM_LOW) / denom) * 100.0, 0.0, 100.0))

    expected_secs = ["education", "skills", "projects", "experience"]
    sections_found = [s for s in expected_secs if s in sections]
    sections_missing = [s for s in expected_secs if s not in sections]
    sec_pts = 0.0
    if "education" in sections:
        sec_pts += 25.0
    if "skills" in sections:
        sec_pts += 25.0
    if "projects" in sections or "experience" in sections:
        sec_pts += 30.0
    if signals.get("has_email") or signals.get("has_linkedin") or signals.get("has_github"):
        sec_pts += 20.0

    fmt_pts = 0.0
    if 1 <= stats["pages"] <= 2:
        fmt_pts += 30.0
    elif stats["pages"] == 3:
        fmt_pts += 15.0
    if stats["bullets"] >= 4:
        fmt_pts += 20.0
    fmt_pts += min(20.0, (stats["action_verb_pct"] / 60.0) * 20.0)
    fmt_pts += min(20.0, (stats["quantified_pct"] / 40.0) * 20.0)
    if signals.get("has_github") or signals.get("has_linkedin"):
        fmt_pts += 10.0

    ocr_note = ""
    if stats["ocr_used"]:
        fmt_pts *= 0.5
        ocr_note = " Halved because OCR was required (many ATS products cannot read scanned resumes)."

    ats_score = int(
        round(
            ATS_WEIGHTS["skill_coverage"] * skill_cov
            + ATS_WEIGHTS["semantic_match"] * sem_score
            + ATS_WEIGHTS["section_completeness"] * sec_pts
            + ATS_WEIGHTS["format_quality"] * fmt_pts
        )
    )
    ats_score = max(0, min(100, ats_score))

    breakdown = {
        "skill_coverage": {
            "score": round(skill_cov, 1),
            "weight": ATS_WEIGHTS["skill_coverage"],
            "explanation": f"Matched {len(matched)} of {len(required)} target technology skills.",
        },
        "semantic_match": {
            "score": round(sem_score, 1),
            "weight": ATS_WEIGHTS["semantic_match"],
            "explanation": f"Cosine similarity ({raw_sim:.2f}) between resume chunks and target role/JD.",
        },
        "section_completeness": {
            "score": round(sec_pts, 1),
            "weight": ATS_WEIGHTS["section_completeness"],
            "explanation": f"Found {len(sections_found)}/4 core sections plus contact signals.",
        },
        "format_quality": {
            "score": round(fmt_pts, 1),
            "weight": ATS_WEIGHTS["format_quality"],
            "explanation": f"{stats['pages']} page(s), {stats['bullets']} bullets, {stats['quantified_pct']}% quantified.{ocr_note}",
        },
    }

    tips: list[dict[str, str]] = []
    if stats["ocr_used"]:
        tips.append({
            "priority": "high",
            "title": "Export a text-based PDF",
            "detail": "Your resume was read by OCR. Many company ATS tools cannot read scanned resumes; export a text-based PDF from Word or Google Docs.",
            "example": "File -> Download -> PDF Document (.pdf)",
        })
    if sections_missing:
        tips.append({
            "priority": "high",
            "title": f"Add missing section(s): {', '.join(sections_missing)}",
            "detail": "Standard ATS parsers look for explicit headings like Education, Skills, Projects, and Experience.",
            "example": "PROJECTS\n- CareerGPT | Flask, React, MongoDB",
        })
    if missing:
        top_names = ", ".join(m["name"] for m in missing[:4])
        tips.append({
            "priority": "high",
            "title": "Bridge high-importance target keywords",
            "detail": f"Your target role asks for {top_names}; add them only if you really know them.",
            "example": f"Technical Skills: {', '.join(resume_skills[:4] + [m['name'] for m in missing[:2]])}",
        })
    if stats["quantified_pct"] < 25.0:
        tips.append({
            "priority": "medium",
            "title": "Quantify your project & internship bullets",
            "detail": "Few bullet points include numbers or percentages. Measurable outcomes stand out to both ATS and reviewers.",
            "example": "Reduced API p95 latency by 38% across 12 Flask endpoints using Redis caching.",
        })
    lower_text = text.lower()
    weak_found = [p for p in WEAK_PHRASES if p in lower_text]
    if weak_found:
        tips.append({
            "priority": "medium",
            "title": f"Replace passive phrase '{weak_found[0]}'",
            "detail": "Start bullets with strong action verbs instead of passive phrases.",
            "example": "Built and deployed a REST API serving 500+ student queries/day.",
        })
    if not signals.get("has_github") or not signals.get("has_linkedin"):
        tips.append({
            "priority": "low",
            "title": "Include GitHub and LinkedIn URLs",
            "detail": "Recruiters and automated parsers look for clickable profile links in the header.",
            "example": "github.com/your-handle | linkedin.com/in/your-handle",
        })
    if stats["words"] < 150 or stats["pages"] > 2:
        tips.append({
            "priority": "medium",
            "title": "Adjust resume length",
            "detail": "Aim for 1–2 concise pages (300–750 words) for fresher/internship roles.",
            "example": "Keep 3–4 impact bullets per project.",
        })

    priority_rank = {"high": 0, "medium": 1, "low": 2}
    tips.sort(key=lambda t: priority_rank.get(t["priority"], 3))

    return {
        "ats_score": ats_score,
        "breakdown": breakdown,
        "matched_keywords": matched,
        "missing_keywords": missing,
        "extra_skills": extra,
        "soft_skills_mentioned": soft_skills_mentioned,
        "extracted_skills": resume_skills,
        "skills_by_section": skills_by_section,
        "sections_found": sections_found,
        "sections_missing": sections_missing,
        "stats": stats,
        "tips": tips[:8],
        "detected_links": parsed["detected_links"],
        "extracted_text_preview": text[:PREVIEW_CHARS],
        "target_n_postings": target.get("n_postings"),
        "target_source_note": target.get("source_note"),
    }

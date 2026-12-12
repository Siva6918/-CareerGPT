"""Module 4: Semantic Job Recommender service."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from modules.jobs import config as jobs_cfg
from modules.jobs.engine import get_jobs_index
from modules.resume.tracks import get_track_requirements
from modules.skills.mapper import get_display_name, get_skills_mapper


class JobServiceError(Exception):
    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _norm_key(val: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(val or "").lower()).strip()


def _is_fresher_friendly(title: str, exp_level: str) -> bool:
    exp_low = (exp_level or "").strip().lower()
    if exp_low in jobs_cfg.FRESHER_EXPERIENCE_LEVELS:
        return True
    t_low = (title or "").lower()
    return any(re.search(rf"\b{re.escape(kw)}\b", t_low) for kw in jobs_cfg.FRESHER_TITLE_KEYWORDS)


def _extract_portfolio_skills(portfolio: dict[str, Any] | None) -> list[str]:
    if not portfolio:
        return []
    sec = (portfolio.get("sections") or {}).get("skills") or {}
    items = sec.get("items") or []
    out: list[str] = []
    for item in items:
        if isinstance(item, str):
            val = item.strip()
        elif isinstance(item, dict):
            val = str(item.get("name") or item.get("skill") or "").strip()
        else:
            val = ""
        if val:
            out.append(val)
    return out


def _resolve_target(
    track_or_soc: str | None,
    profile: dict[str, Any] | None,
    db: Any,
    models_dir: str | None,
) -> tuple[str, list[str]]:
    tracks = get_track_requirements(models_dir)
    raw = (track_or_soc or (profile or {}).get("target_role_soc") or "").strip()
    if raw.startswith("track:"):
        tid = raw.split("track:", 1)[1]
        if tid in tracks:
            trk = tracks[tid]
            req = [s["display_name"] for s in trk.get("skills", [])]
            return trk["track"], req
    elif raw in tracks:
        trk = tracks[raw]
        req = [s["display_name"] for s in trk.get("skills", [])]
        return trk["track"], req

    if raw and db is not None:
        role = db["onet_roles"].find_one({"soc_code": raw}, {"_id": 0, "title": 1})
        if role and role.get("title"):
            return str(role["title"]), []

    title = str((profile or {}).get("target_role_title") or "").strip()
    if title:
        return title, []
    return "Software Developer", []


def build_student_query(
    user_id: str,
    db: Any,
    resume_id: str | None = None,
    track: str | None = None,
    override_skills: list[str] | None = None,
    models_dir: str | None = None,
) -> tuple[str, list[str], dict[str, Any]]:
    """Build privacy-safe search query from resume + confirmed profile skills + target track."""
    resume_doc: dict[str, Any] | None = None
    if db is not None:
        if resume_id:
            resume_doc = db["resumes"].find_one({"id": resume_id, "owner_id": user_id})
            if not resume_doc:
                raise JobServiceError("RESUME_NOT_FOUND", "Resume not found for this account.", 404)
        else:
            candidates = list(db["resumes"].find({"owner_id": user_id}))
            if candidates:
                candidates.sort(key=lambda r: str(r.get("created_at") or r.get("uploaded_at") or ""), reverse=True)
                resume_doc = candidates[0]

    profile = db["profiles"].find_one({"user_id": user_id}) if db is not None else None
    portfolio = db["portfolios"].find_one({"user_id": user_id}) if db is not None else None

    target_title, track_req_skills = _resolve_target(track, profile, db, models_dir)
    track_req_low = {s.lower() for s in track_req_skills}

    # Merge confirmed portfolio skills + resume extracted skills (or override_skills if provided)
    if override_skills is not None:
        raw_skills = [str(s).strip() for s in override_skills if str(s).strip()]
    else:
        prof_skills = _extract_portfolio_skills(portfolio)
        res_skills = [get_display_name(s) for s in (resume_doc or {}).get("extracted_skills", [])]
        raw_skills = prof_skills + res_skills

    # Deduplicate preserving order, placing skills in the track's requirement list first
    seen_low: set[str] = set()
    prioritized: list[str] = []
    secondary: list[str] = []
    for sk in raw_skills:
        disp = get_display_name(sk) if sk.lower() == sk else sk
        low = disp.lower()
        if low in seen_low:
            continue
        seen_low.add(low)
        if low in track_req_low:
            prioritized.append(disp)
        else:
            secondary.append(disp)
    ordered_skills = (prioritized + secondary)[:25]

    # Projects or Summary snippet (~150 words), never name/email/phone
    proj_or_sum = ""
    if resume_doc:
        secs = resume_doc.get("sections") or {}
        snippet_src = secs.get("projects") or secs.get("summary") or secs.get("experience") or ""
        words = str(snippet_src).split()[:150]
        proj_or_sum = " ".join(words)

    if not resume_doc and not ordered_skills:
        raise JobServiceError(
            "NO_PROFILE_DATA",
            "Upload a resume or add skills to your profile to get personalized job matches.",
            400,
        )

    parts = [f"{target_title}."]
    if ordered_skills:
        parts.append(f"Skills: {', '.join(ordered_skills)}.")
    if proj_or_sum:
        parts.append(proj_or_sum)
    query_text = " ".join(parts).strip()

    query_summary = {
        "track_or_role": target_title,
        "skills_used": ordered_skills,
        "resume_used": resume_doc.get("filename") if resume_doc else None,
        "resume_id": (resume_doc.get("id") or resume_doc.get("resume_id")) if resume_doc else None,
    }
    return query_text, ordered_skills, query_summary


def recommend_jobs_from_query(
    query_text: str,
    student_skills: list[str],
    query_summary: dict[str, Any],
    k: int = jobs_cfg.DEFAULT_K,
    filters: dict[str, Any] | None = None,
    models_dir: str | None = None,
) -> dict[str, Any]:
    """Retrieve FAISS top-100, filter, hybrid-score, dedupe, and enforce company cap."""
    engine = get_jobs_index(models_dir)
    scores, indices = engine.search_vectors(query_text, top_k=jobs_cfg.FAISS_TOP_K)

    flt = filters or {}
    exp_filter = str(flt.get("experience") or "").strip()
    wt_filter = str(flt.get("work_type") or "").strip()
    remote_only = bool(flt.get("remote", False))
    loc_query = str(flt.get("location_query") or "").strip().lower()

    student_low = {s.lower() for s in student_skills}
    # Expand student skill canonical keys via mapper so aliases match cleanly
    mapper = get_skills_mapper(models_dir)
    for sk in student_skills:
        for c in mapper.extract_skills(sk):
            student_low.add(get_display_name(c).lower())
            student_low.add(c.lower())

    sim_span = max(1e-6, jobs_cfg.SEMANTIC_SIM_HIGH - jobs_cfg.SEMANTIC_SIM_LOW)
    w_sem = jobs_cfg.HYBRID_WEIGHTS["semantic"]
    w_sk = jobs_cfg.HYBRID_WEIGHTS["skill_overlap"]

    candidates: list[dict[str, Any]] = []
    for sim_raw, idx_raw in zip(scores.tolist(), indices.tolist()):
        idx = int(idx_raw)
        if idx < 0:
            continue
        rec = engine.get_record(idx)
        title = str(rec.get("title") or "")
        company = str(rec.get("company") or "Unknown")
        location = str(rec.get("location") or "")
        work_type = str(rec.get("work_type") or "")
        exp_level = str(rec.get("experience_level") or "")

        if exp_filter and exp_filter.lower() != "any" and exp_level.lower() != exp_filter.lower():
            continue
        if wt_filter and wt_filter.lower() != "any" and work_type.lower() != wt_filter.lower():
            continue
        if remote_only and ("remote" not in location.lower() and "remote" not in title.lower()):
            continue
        if loc_query and loc_query not in location.lower():
            continue

        sem_norm = max(0.0, min(100.0, ((float(sim_raw) - jobs_cfg.SEMANTIC_SIM_LOW) / sim_span) * 100.0))
        job_skills = engine.extract_job_skills(idx)
        matched = [s for s in job_skills if s.lower() in student_low]
        missing = [s for s in job_skills if s.lower() not in student_low][:8]

        if job_skills:
            skill_overlap = (len(matched) / len(job_skills)) * 100.0
        else:
            skill_overlap = 0.0

        match_pct = int(round(w_sem * sem_norm + w_sk * skill_overlap))
        fresher = _is_fresher_friendly(title, exp_level)

        candidates.append({
            "job_id": str(rec.get("job_id")),
            "title": title,
            "company": company,
            "location": location,
            "work_type": work_type or None,
            "experience_level": exp_level or None,
            "posted": None,
            "snippet": str(rec.get("snippet") or ""),
            "url": str(rec.get("posting_url") or "") or None,
            "match_pct": match_pct,
            "breakdown": {
                "semantic": round(sem_norm, 1),
                "skill_overlap": round(skill_overlap, 1),
            },
            "matched_skills": matched,
            "missing_skills": missing,
            "key_skills": job_skills[:8],
            "fresher_friendly": fresher,
        })

    # Sort strictly by match_pct descending; fresher-friendly wins ties, then semantic
    candidates.sort(
        key=lambda j: (j["match_pct"], 1 if j["fresher_friendly"] else 0, j["breakdown"]["semantic"]),
        reverse=True,
    )

    # Deduplicate (company, normalized title) and cap max 2 per company in top 10
    seen_pairs: set[tuple[str, str]] = set()
    company_counts_top10: dict[str, int] = {}
    final_jobs: list[dict[str, Any]] = []
    limit_k = max(1, min(int(k), jobs_cfg.MAX_K))

    for job in candidates:
        comp_key = _norm_key(job["company"])
        title_key = _norm_key(job["title"])
        if (comp_key, title_key) in seen_pairs:
            continue
        if len(final_jobs) < 10:
            if company_counts_top10.get(comp_key, 0) >= jobs_cfg.MAX_PER_COMPANY_TOP10:
                continue
            company_counts_top10[comp_key] = company_counts_top10.get(comp_key, 0) + 1
        seen_pairs.add((comp_key, title_key))
        final_jobs.append(job)
        if len(final_jobs) >= limit_k:
            break

    return {
        "jobs": final_jobs,
        "query_summary": query_summary,
        "dataset_note": jobs_cfg.DATASET_NOTE,
        "total_candidates": len(candidates),
    }


def recommend_jobs_for_user(
    user_id: str,
    db: Any,
    resume_id: str | None = None,
    track: str | None = None,
    k: int = jobs_cfg.DEFAULT_K,
    filters: dict[str, Any] | None = None,
    override_skills: list[str] | None = None,
    models_dir: str | None = None,
) -> dict[str, Any]:
    query_text, student_skills, query_summary = build_student_query(
        user_id=user_id,
        db=db,
        resume_id=resume_id,
        track=track,
        override_skills=override_skills,
        models_dir=models_dir,
    )
    res = None
    if not override_skills or True:
        from modules.jobs.live_jobs import has_live_job_keys, search_live_jobs

        if has_live_job_keys():
            try:
                flt = filters or {}
                loc_q = str(flt.get("location_query") or "").strip()
                rem = bool(flt.get("remote", False))
                exp_f = str(flt.get("experience") or "").strip().lower()
                wt_f = str(flt.get("work_type") or "").strip().lower()

                raw_live = search_live_jobs(
                    q=query_summary.get("track_or_role") or "software developer",
                    location=loc_q,
                    remote=rem,
                )
                mapper = get_skills_mapper(models_dir)
                student_low = {s.lower() for s in student_skills}
                for sk in student_skills:
                    for c in mapper.extract_skills(sk):
                        student_low.add(get_display_name(c).lower())
                        student_low.add(c.lower())

                scored: list[dict[str, Any]] = []
                for j in raw_live:
                    title = j.get("title") or ""
                    desc = j.get("description") or ""
                    wt = str(j.get("work_type") or "")
                    if wt_f and wt_f != "any" and wt and wt_f not in wt.lower():
                        continue
                    if exp_f and exp_f != "any":
                        exp_blob = f"{title} {desc}".lower()
                        if exp_f == "internship" and "intern" not in exp_blob:
                            continue
                        if exp_f == "entry level" and any(x in exp_blob for x in ("senior", "staff", "principal", "lead", "8+ years", "5+ years")):
                            continue
                    extracted = [get_display_name(c) for c in mapper.extract_skills(f"{title} {desc}")]
                    matched = [s for s in extracted if s.lower() in student_low]
                    missing = [s for s in extracted if s.lower() not in student_low][:8]
                    overlap = round((len(matched) / len(extracted)) * 100.0) if extracted else 50
                    match_pct = int(max(35, min(98, round(45 + 0.55 * overlap)))) if extracted else 55
                    scored.append({
                        "job_id": j["job_id"],
                        "title": title,
                        "company": j.get("company") or "",
                        "location": j.get("location") or "India",
                        "work_type": wt or "Full-time",
                        "experience_level": j.get("experience_level") or "",
                        "posted": j.get("postedAt"),
                        "postedAt": j.get("postedAt"),
                        "source": j.get("source") or "Adzuna",
                        "snippet": desc,
                        "url": j.get("url"),
                        "match_pct": match_pct,
                        "breakdown": {"semantic": 65, "skill_overlap": int(overlap)},
                        "matched_skills": matched[:8],
                        "missing_skills": missing,
                        "key_skills": extracted[:8],
                    })

                scored.sort(key=lambda x: x["match_pct"], reverse=True)
                res = {
                    "jobs": scored[: min(max(1, k), jobs_cfg.MAX_K)],
                    "query_summary": query_summary,
                    "dataset_note": "Live India job listings (last 30 days)",
                    "attribution": {"text": "Jobs by Adzuna", "url": "https://www.adzuna.in"},
                    "total_candidates": len(scored),
                    "live": True,
                }
            except Exception:
                res = None

    if res is None:
        res = recommend_jobs_from_query(
            query_text=query_text,
            student_skills=student_skills,
            query_summary=query_summary,
            k=k,
            filters=filters,
            models_dir=models_dir,
        )

    if db is not None and res["jobs"]:
        top5 = res["jobs"][:5]
        top5_avg = round(sum(j["match_pct"] for j in top5) / len(top5), 1)
        db["users"].update_one(
            {"id": user_id},
            {"$set": {"latest_scores.jobs": {"top5_avg_match": top5_avg, "top1_match": top5[0]["match_pct"], "at": _now_iso()}}},
        )
    return res


def get_facets(models_dir: str | None = None) -> dict[str, Any]:
    facets = get_jobs_index(models_dir).get_facets()
    facets["dataset_note"] = jobs_cfg.DATASET_NOTE
    return facets


def get_job_detail(
    job_id: str,
    user_id: str | None = None,
    db: Any = None,
    models_dir: str | None = None,
) -> dict[str, Any] | None:
    engine = get_jobs_index(models_dir)
    idx = engine.id_to_idx.get(str(job_id))
    if idx is None:
        return None
    rec = engine.get_record(idx)
    is_saved = False
    if db is not None and user_id:
        is_saved = db["saved_jobs"].find_one({"user_id": user_id, "job_id": str(job_id)}) is not None
    return {
        "job_id": str(rec.get("job_id")),
        "title": str(rec.get("title") or ""),
        "company": str(rec.get("company") or ""),
        "location": str(rec.get("location") or ""),
        "work_type": rec.get("work_type"),
        "experience_level": rec.get("experience_level"),
        "skills": rec.get("skills"),
        "extracted_skills": engine.extract_job_skills(idx),
        "snippet": str(rec.get("snippet") or ""),
        "url": str(rec.get("posting_url") or "") or None,
        "is_saved": is_saved,
        "dataset_note": jobs_cfg.DATASET_NOTE,
    }


def save_job(
    user_id: str,
    job_id: str,
    db: Any,
    models_dir: str | None = None,
    job_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    detail = None
    if str(job_id).startswith("live_") and isinstance(job_data, dict):
        detail = {
            "job_id": str(job_id),
            "title": str(job_data.get("title") or ""),
            "company": str(job_data.get("company") or ""),
            "location": str(job_data.get("location") or ""),
            "work_type": job_data.get("work_type"),
            "experience_level": job_data.get("experience_level"),
            "snippet": str(job_data.get("snippet") or job_data.get("description") or ""),
            "url": job_data.get("url"),
            "source": job_data.get("source"),
            "postedAt": job_data.get("postedAt") or job_data.get("posted"),
            "key_skills": list(job_data.get("key_skills") or job_data.get("matched_skills") or [])[:8],
        }
    else:
        detail = get_job_detail(job_id, models_dir=models_dir)
    if detail is None:
        raise JobServiceError("JOB_NOT_FOUND", "Job posting not found.", 404)
    doc: dict[str, Any] = {
        "user_id": user_id,
        "job_id": str(job_id),
        "saved_at": _now_iso(),
    }
    if str(job_id).startswith("live_"):
        doc["job"] = detail
    if db is not None:
        db["saved_jobs"].update_one(
            {"user_id": user_id, "job_id": str(job_id)},
            {"$set": doc},
            upsert=True,
        )
    return {"saved": True, "job_id": str(job_id)}


def unsave_job(user_id: str, job_id: str, db: Any) -> dict[str, Any]:
    if db is not None:
        db["saved_jobs"].delete_one({"user_id": user_id, "job_id": str(job_id)})
    return {"saved": False, "job_id": str(job_id)}


def list_saved_jobs(user_id: str, db: Any, models_dir: str | None = None) -> list[dict[str, Any]]:
    if db is None:
        return []
    rows = list(db["saved_jobs"].find({"user_id": user_id}))
    rows.sort(key=lambda r: str(r.get("saved_at") or ""), reverse=True)
    engine = get_jobs_index(models_dir)
    out: list[dict[str, Any]] = []
    for row in rows:
        jid = str(row.get("job_id") or "")
        if isinstance(row.get("job"), dict):
            item = dict(row["job"])
            item["saved_at"] = row.get("saved_at")
            out.append(item)
            continue
        idx = engine.id_to_idx.get(jid)
        if idx is None:
            continue
        rec = engine.get_record(idx)
        out.append({
            "job_id": jid,
            "title": str(rec.get("title") or ""),
            "company": str(rec.get("company") or ""),
            "location": str(rec.get("location") or ""),
            "work_type": rec.get("work_type"),
            "experience_level": rec.get("experience_level"),
            "snippet": str(rec.get("snippet") or ""),
            "url": str(rec.get("posting_url") or "") or None,
            "key_skills": engine.extract_job_skills(idx)[:8],
            "saved_at": row.get("saved_at"),
        })
    return out

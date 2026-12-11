"""Read-only observation tools for the Mentor Agent (no PII, no raw text)."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any

from modules.crs import service as crs_service
from modules.mentor import config


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(val: Any) -> datetime | None:
    if not val or not isinstance(val, str):
        return None
    try:
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _age_days(iso_str: str | None) -> float | None:
    dt = _parse_iso(iso_str)
    if dt is None:
        return None
    return round(max(0.0, (_now() - dt).total_seconds() / 86400.0), 1)


def _find_user(db: Any, user_id: str) -> dict[str, Any]:
    doc = db["users"].find_one({"id": user_id}, {"_id": 0, "latest_scores": 1, "mentor_settings": 1})
    if not doc:
        doc = db["users"].find_one({"user_id": user_id}, {"_id": 0, "latest_scores": 1, "mentor_settings": 1})
    return doc or {}


def _latest_doc(db: Any, collection: str, query: dict[str, Any], sort_key: str) -> dict[str, Any] | None:
    docs = list(db[collection].find(query, {"_id": 0}))
    if not docs:
        return None
    docs.sort(key=lambda d: str(d.get(sort_key) or ""), reverse=True)
    return docs[0]


def get_user_state(user_id: str, db: Any) -> dict[str, Any]:
    if db is None:
        return {"onboarding_done": False, "target_role": None, "modules": {}, "profile_complete": False}

    user_doc = _find_user(db, user_id)
    latest = user_doc.get("latest_scores") or {}
    profile = db["profiles"].find_one({"user_id": user_id}, {"_id": 0}) or {}

    onboarding_done = bool(
        profile.get("onboarding_done")
        or (profile.get("cgpa") is not None and (profile.get("target_role_title") or profile.get("target_role_soc")))
    )

    ats_at = (latest.get("ats") or {}).get("at")
    iv_at = (latest.get("interview") or {}).get("at")
    sg_at = (latest.get("skillgap") or {}).get("at")
    rm_at = (latest.get("roadmap_progress") or {}).get("at")
    jobs_at = (latest.get("jobs") or {}).get("at")

    has_ats = bool(latest.get("ats")) or bool(_latest_doc(db, "resume_analyses", {"owner_id": user_id}, "created_at"))
    has_iv = bool(latest.get("interview")) or bool(
        _latest_doc(db, "interview_sessions", {"owner_id": user_id, "status": "finished"}, "finished_at")
    )
    has_sg = bool(latest.get("skillgap")) or bool(_latest_doc(db, "skillgap_analyses", {"user_id": user_id}, "created_at"))
    has_jobs = bool(latest.get("jobs"))

    return {
        "onboarding_done": onboarding_done,
        "profile_complete": profile.get("cgpa") is not None,
        "target_role": profile.get("target_role_title") or profile.get("target_track") or profile.get("target_role_soc"),
        "modules": {
            "ats": {"present": has_ats, "age_days": _age_days(ats_at)},
            "interview": {"present": has_iv, "age_days": _age_days(iv_at)},
            "skillgap": {"present": has_sg, "age_days": _age_days(sg_at)},
            "roadmap": {"present": bool(latest.get("roadmap_progress")), "age_days": _age_days(rm_at)},
            "jobs": {"present": has_jobs, "age_days": _age_days(jobs_at)},
        },
        "mentor_settings": user_doc.get("mentor_settings") or {"use_llm": True, "snooze_hours": config.DEFAULT_SNOOZE_HOURS},
    }


def get_crs_breakdown(user_id: str, db: Any) -> dict[str, Any]:
    res = crs_service.compute_crs(user_id, db)
    return {
        "crs": res.get("crs"),
        "band": res.get("band"),
        "mode": res.get("mode"),
        "confidence": res.get("confidence"),
        "features": {
            k: {
                "value": v.get("value"),
                "raw_value": v.get("raw_value"),
                "available": v.get("available"),
                "stale": v.get("stale"),
            }
            for k, v in (res.get("features") or {}).items()
        },
        "next_actions": res.get("next_actions") or [],
        "missing_inputs": res.get("missing_inputs") or [],
    }


def get_resume_findings(user_id: str, db: Any) -> dict[str, Any]:
    if db is None:
        return {"present": False, "ats_score": None, "top_tips": [], "missing_skills": []}
    ra = _latest_doc(db, "resume_analyses", {"owner_id": user_id}, "created_at")
    if not ra:
        return {"present": False, "ats_score": None, "top_tips": [], "missing_skills": []}

    tips = ra.get("tips") or []
    top_tips = []
    for t in tips[:3]:
        if isinstance(t, dict):
            top_tips.append(str(t.get("text") or t.get("message") or t.get("tip") or ""))
        else:
            top_tips.append(str(t))
    missing = [str(s.get("name") if isinstance(s, dict) else s) for s in (ra.get("missing_skills") or [])[:3]]
    return {
        "present": True,
        "ats_score": ra.get("ats_score"),
        "target_label": ra.get("target_label"),
        "top_tips": [t for t in top_tips if t],
        "missing_skills": missing,
    }


def get_interview_findings(user_id: str, db: Any) -> dict[str, Any]:
    if db is None:
        return {"present": False, "answer_quality": None, "dimension_means": {}, "weakest_dimension": None, "common_missing_points": [], "composure": None}
    sess = _latest_doc(db, "interview_sessions", {"owner_id": user_id, "status": "finished"}, "finished_at")
    if not sess:
        user_doc = _find_user(db, user_id)
        iv = (user_doc.get("latest_scores") or {}).get("interview")
        if not iv:
            return {"present": False, "answer_quality": None, "dimension_means": {}, "weakest_dimension": None, "common_missing_points": [], "composure": None}
        dims = iv.get("dimension_means") or {}
        weakest = min(dims, key=lambda k: dims[k]) if dims else None
        return {
            "present": True,
            "answer_quality": iv.get("answer_quality"),
            "dimension_means": dims,
            "weakest_dimension": weakest,
            "common_missing_points": [],
            "composure": iv.get("composure"),
        }

    dims = sess.get("dimension_means") or {}
    weakest = min(dims, key=lambda k: dims[k]) if dims else None
    missing_counter: Counter[str] = Counter()
    for q in sess.get("questions") or []:
        for mp in q.get("missing_points") or []:
            if mp:
                missing_counter[str(mp)] += 1

    return {
        "present": True,
        "answer_quality": sess.get("answer_quality"),
        "dimension_means": dims,
        "weakest_dimension": weakest,
        "common_missing_points": [m for m, _ in missing_counter.most_common(3)],
        "composure": sess.get("composure"),
    }


def get_roadmap_status(user_id: str, db: Any) -> dict[str, Any]:
    if db is None:
        return {"has_roadmap": False, "progress_pct": 0, "tasks_due": 0, "next_task": None, "stalled_days": 0.0}
    rm = _latest_doc(db, "roadmaps", {"owner_id": user_id}, "created_at")
    if not rm:
        user_doc = _find_user(db, user_id)
        rp = (user_doc.get("latest_scores") or {}).get("roadmap_progress")
        if not rp:
            return {"has_roadmap": False, "progress_pct": 0, "tasks_due": 0, "next_task": None, "stalled_days": 0.0}
        return {
            "has_roadmap": True,
            "progress_pct": int(rp.get("pct") or 0),
            "tasks_due": 1 if int(rp.get("pct") or 0) < 100 else 0,
            "next_task": None,
            "stalled_days": _age_days(rp.get("at")) or 0.0,
        }

    tasks_due = 0
    next_task = None
    for wk in rm.get("weeks") or []:
        for t in wk.get("tasks") or []:
            if not t.get("done"):
                tasks_due += 1
                if next_task is None:
                    next_task = {"id": t.get("id"), "title": t.get("title"), "skill": t.get("skill")}

    user_doc = _find_user(db, user_id)
    rp_at = ((user_doc.get("latest_scores") or {}).get("roadmap_progress") or {}).get("at") or rm.get("created_at")
    return {
        "has_roadmap": True,
        "progress_pct": int(rm.get("progress_pct") or 0),
        "tasks_due": tasks_due,
        "next_task": next_task,
        "stalled_days": _age_days(rp_at) or 0.0,
    }


def get_action_history(user_id: str, db: Any, limit: int = 10) -> dict[str, Any]:
    if db is None:
        return {"items": [], "last_outcome": None}

    docs = list(db["mentor_log"].find({"user_id": user_id}, {"_id": 0}))
    docs.sort(key=lambda d: str(d.get("created_at") or ""), reverse=True)

    now = _now()
    for d in docs:
        if d.get("status") == "open":
            dt = _parse_iso(d.get("created_at"))
            if dt is not None and (now - dt).total_seconds() > config.EXPIRE_DAYS * 86400:
                d["status"] = "expired"
                db["mentor_log"].update_one(
                    {"user_id": user_id, "action_id": d["action_id"]},
                    {"$set": {"status": "expired"}},
                )

    last_outcome = None
    for d in docs:
        if d.get("status") == "done" and d.get("outcome"):
            last_outcome = {
                "action_id": d.get("action_id"),
                "type": d.get("type"),
                "crs_delta": (d.get("outcome") or {}).get("crs_delta"),
                "feature_delta": (d.get("outcome") or {}).get("feature_delta"),
                "at": (d.get("outcome") or {}).get("at"),
            }
            break

    return {"items": docs[:limit], "last_outcome": last_outcome}


def build_observation(user_id: str, db: Any) -> dict[str, Any]:
    return {
        "user_state": get_user_state(user_id, db),
        "crs": get_crs_breakdown(user_id, db),
        "resume": get_resume_findings(user_id, db),
        "interview": get_interview_findings(user_id, db),
        "roadmap": get_roadmap_status(user_id, db),
        "history": get_action_history(user_id, db),
    }

"""Mentor Agent service: hybrid LLM guardrail, caching, and closed-loop reflection."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from pydantic import BaseModel, Field

import llm_client
from app.extensions import get_db
from modules.crs import service as crs_service
from modules.mentor import config, policy, tools

_DECISION_CACHE: dict[str, dict[str, Any]] = {}


class MentorLLMOutput(BaseModel):
    chosen_action_type: str
    rationale: str = Field(min_length=3, max_length=400)
    message: str = Field(min_length=5, max_length=500)
    tip: str | None = Field(default=None, max_length=250)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat()


def _truncate_words(text: str, max_words: int) -> str:
    words = (text or "").split()
    if len(words) <= max_words:
        return " ".join(words)
    return " ".join(words[:max_words]).rstrip(",;:") + "..."


def _compute_state_hash(obs: dict[str, Any]) -> str:
    crs = obs.get("crs") or {}
    payload = {
        "crs": crs.get("crs"),
        "features": {k: (v or {}).get("value") for k, v in (crs.get("features") or {}).items()},
        "modules": obs.get("user_state", {}).get("modules"),
        "roadmap_pct": (obs.get("roadmap") or {}).get("progress_pct"),
        "stalled_days": (obs.get("roadmap") or {}).get("stalled_days"),
        "last_outcome": (obs.get("history") or {}).get("last_outcome"),
    }
    raw = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def invalidate_cache(user_id: str) -> None:
    keys = [k for k in _DECISION_CACHE if k.startswith(f"{user_id}:")]
    for k in keys:
        _DECISION_CACHE.pop(k, None)


def _template_copy(candidate: dict[str, Any], obs: dict[str, Any]) -> tuple[str, str, str | None]:
    atype = candidate["type"]
    payload = candidate.get("payload") or {}
    last_out = (obs.get("history") or {}).get("last_outcome")
    prefix = ""
    if last_out and last_out.get("crs_delta") is not None:
        delta = int(last_out["crs_delta"])
        if delta > 0:
            prefix = f"Your last step lifted your readiness by +{delta} points! "
        elif delta == 0:
            prefix = "Nice follow-through on your last step. "

    if atype == "complete_profile":
        return (
            "Your profile and target role are needed before we can benchmark your readiness.",
            f"{prefix}Let's start by adding your academic details and target role so I can tailor your plan.",
            "Set your target track to unlock ATS and skill-gap checks.",
        )
    if atype == "fix_resume":
        if "GATING_NO_RESUME" in (candidate.get("reason_codes") or []):
            return (
                "No resume analysis found yet.",
                f"{prefix}Upload your resume to get your ATS baseline and see which keywords match your target role.",
                "PDF or DOCX up to 5 MB works best.",
            )
        missing = payload.get("missing_skills") or []
        hint = f" Focus on {missing[0]}." if missing else ""
        return (
            f"Resume ATS has high impact with low effort (potential +{candidate['expected_gain']} pts).",
            f"{prefix}A quick resume tune-up is your fastest readiness win right now.{hint}",
            "Quantify project outcomes with numbers where possible.",
        )
    if atype == "practice_interview":
        dim = payload.get("focus_dimension") or "overall"
        if "GATING_NO_INTERVIEW" in (candidate.get("reason_codes") or []):
            return (
                "No mock interview completed yet.",
                f"{prefix}Try a short mock interview next — answering out loud unlocks both your answer and composure scores.",
                "Start with 3 questions in Practice mode if you want instant feedback.",
            )
        return (
            f"Interview {dim} is currently your weakest measured area (potential +{candidate['expected_gain']} pts).",
            f"{prefix}Let's sharpen your interview {dim} with a focused mock session.",
            "Use the STAR structure: Situation, Task, Action, Result.",
        )
    if atype == "follow_roadmap":
        stalled = payload.get("stalled_days") or 0
        task_title = (payload.get("next_task") or {}).get("title") or "your next roadmap task"
        reason = (
            f"Your roadmap has been paused for {int(stalled)} days."
            if "ROADMAP_STALLED" in (candidate.get("reason_codes") or [])
            else f"Closing core skill gaps can add ~{candidate['expected_gain']} pts."
        )
        return (
            reason,
            f"{prefix}Pick up right where you left off with {task_title} — steady small steps compound fast.",
            "Mark tasks complete as you go to keep your readiness score current.",
        )
    if atype == "update_roadmap":
        return (
            "A skill-gap check aligns your learning plan to your target role.",
            f"{prefix}Run a skill-gap analysis to generate a focused 4-week roadmap.",
            "Rate your current comfort level honestly for a realistic plan.",
        )
    if atype == "explore_jobs":
        return (
            "Your core readiness signals are strong enough to benchmark against live market postings.",
            f"{prefix}Your readiness looks solid — explore matching roles to see how your skills stack up.",
            "Save 3-5 target postings to compare requirements.",
        )
    return (
        "All core readiness areas are at 60%+ with strong overall CRS.",
        f"{prefix}You're in great shape! Keep your resume and mock interviews fresh while applying.",
        None,
    )


def _weakest_dimension_label(obs: dict[str, Any], top_candidate: dict[str, Any]) -> str:
    crs_feats = (obs.get("crs") or {}).get("features") or {}
    avail = {
        k: float(v["value"])
        for k, v in crs_feats.items()
        if k in {"ats_score", "answer_quality", "composure", "skill_readiness", "academics"}
        and v.get("available")
        and v.get("value") is not None
    }
    if avail:
        return min(avail, key=lambda k: avail[k])
    return str(top_candidate.get("target_feature") or "ats_score")


def _try_llm_decision(
    user_id: str,
    obs: dict[str, Any],
    candidates: list[dict[str, Any]],
) -> tuple[dict[str, Any], str, str, str | None, str]:
    """Return (chosen_candidate, rationale, message, tip, mode)."""
    fallback = candidates[0]
    fb_reason, fb_msg, fb_tip = _template_copy(fallback, obs)

    use_llm = bool((obs.get("user_state") or {}).get("mentor_settings", {}).get("use_llm", True))
    if not use_llm:
        return fallback, fb_reason, fb_msg, fb_tip, "rule"

    allowed_types = [c["type"] for c in candidates]
    compact_context = {
        "crs": (obs.get("crs") or {}).get("crs"),
        "band": (obs.get("crs") or {}).get("band"),
        "features": {
            k: round(float(v["value"]) * 100, 1) if v.get("value") is not None else None
            for k, v in ((obs.get("crs") or {}).get("features") or {}).items()
            if k != "coding_solved"
        },
        "resume_ats": (obs.get("resume") or {}).get("ats_score"),
        "resume_missing_skills": (obs.get("resume") or {}).get("missing_skills"),
        "interview_weakest": (obs.get("interview") or {}).get("weakest_dimension"),
        "roadmap_pct": (obs.get("roadmap") or {}).get("progress_pct"),
        "roadmap_stalled_days": (obs.get("roadmap") or {}).get("stalled_days"),
        "last_outcome": (obs.get("history") or {}).get("last_outcome"),
        "candidate_actions": [
            {
                "type": c["type"],
                "reason_codes": c["reason_codes"],
                "expected_gain": c["expected_gain"],
                "payload": c["payload"],
            }
            for c in candidates
        ],
    }

    prompt = (
        "You are CareerGPT's Mentor Agent. Choose the single best next action from `candidate_actions` "
        "(you MUST pick one of their exact `type` strings: "
        + ", ".join(allowed_types)
        + "). Write a concise rationale (<=40 words), an encouraging second-person message (<=50 words, "
        "never promise placement), and an optional practical tip (<=25 words).\n\n"
        f"Student state JSON:\n{json.dumps(compact_context, ensure_ascii=True)}"
    )

    llm_data, _meta = llm_client.generate_json(
        prompt=prompt,
        schema_model=MentorLLMOutput,
        temperature=0.2,
        system="Be warm, encouraging, concise, and factual. Never promise placement or job offers.",
        user_id=user_id,
    )

    if llm_data is None:
        return fallback, fb_reason, fb_msg, fb_tip, "rule"

    chosen = next((c for c in candidates if c["type"] == llm_data.chosen_action_type), None)
    if chosen is None:
        return fallback, fb_reason, fb_msg, fb_tip, "rule"

    msg_lower = llm_data.message.lower()
    if "guarantee" in msg_lower or "promise" in msg_lower:
        return fallback, fb_reason, fb_msg, fb_tip, "rule"

    return (
        chosen,
        _truncate_words(llm_data.rationale, 40),
        _truncate_words(llm_data.message, 50),
        _truncate_words(llm_data.tip, 25) if llm_data.tip else None,
        "llm",
    )


def get_next_recommendation(user_id: str, db: Any | None = None, force_refresh: bool = False) -> dict[str, Any]:
    db = db if db is not None else get_db()
    obs = tools.build_observation(user_id, db)
    state_hash = _compute_state_hash(obs)
    use_llm = bool((obs.get("user_state") or {}).get("mentor_settings", {}).get("use_llm", True))
    cache_key = f"{user_id}:{state_hash}:{int(use_llm)}"

    now_mono = time.monotonic()
    if not force_refresh and cache_key in _DECISION_CACHE:
        cached = _DECISION_CACHE[cache_key]
        if now_mono - cached["ts"] < config.CACHE_TTL_SECONDS:
            return cached["data"]

    candidates = policy.decide_candidates(obs)
    chosen, rationale, message, tip, mode = _try_llm_decision(user_id, obs, candidates)

    crs_before = (obs.get("crs") or {}).get("crs")
    features_before = {
        k: (v or {}).get("value")
        for k, v in ((obs.get("crs") or {}).get("features") or {}).items()
    }

    if db is not None:
        db["mentor_log"].insert_one(
            {
                "action_id": chosen["action_id"],
                "user_id": user_id,
                "type": chosen["type"],
                "payload": chosen["payload"],
                "reason_codes": chosen["reason_codes"],
                "target_feature": chosen["target_feature"],
                "expected_gain": chosen["expected_gain"],
                "route": chosen["route"],
                "label": chosen["label"],
                "crs_before": crs_before,
                "features_before": features_before,
                "status": "open",
                "mode": mode,
                "created_at": _now_iso(),
            }
        )

    weakest = _weakest_dimension_label(obs, chosen)
    result = {
        "action_id": chosen["action_id"],
        "weakest_dimension": weakest,
        "reason": rationale,
        "reason_codes": chosen["reason_codes"],
        "action": {
            "type": chosen["type"],
            "payload": chosen["payload"],
            "route": chosen["route"],
            "label": chosen["label"],
        },
        "message": message,
        "tip": tip,
        "expected_gain": chosen["expected_gain"],
        "mode": mode,
        "last_outcome": (obs.get("history") or {}).get("last_outcome"),
        "context_chips": _build_context_chips(obs),
        "settings": (obs.get("user_state") or {}).get("mentor_settings"),
    }

    _DECISION_CACHE[cache_key] = {"ts": now_mono, "data": result}
    return result


def _build_context_chips(obs: dict[str, Any]) -> list[str]:
    chips: list[str] = []
    ats = (obs.get("resume") or {}).get("ats_score")
    if ats is not None:
        chips.append(f"ATS {int(round(float(ats)))}")
    iv = obs.get("interview") or {}
    weak = iv.get("weakest_dimension")
    if weak and (iv.get("dimension_means") or {}).get(weak) is not None:
        chips.append(f"{weak.capitalize()} {round(float(iv['dimension_means'][weak]), 1)}/10")
    rm = obs.get("roadmap") or {}
    if rm.get("has_roadmap"):
        chips.append(f"Roadmap {rm.get('progress_pct', 0)}%")
    crs_val = (obs.get("crs") or {}).get("crs")
    if crs_val is not None:
        chips.append(f"CRS {crs_val}/100")
    return chips


def submit_feedback(
    user_id: str,
    action_id: str,
    status: str,
    snooze_hours: int | None = None,
    db: Any | None = None,
) -> dict[str, Any]:
    db = db if db is not None else get_db()
    if db is None:
        return {"action_id": action_id, "status": status}

    item = db["mentor_log"].find_one({"user_id": user_id, "action_id": action_id}, {"_id": 0})
    if not item:
        raise KeyError("Action not found")

    update_fields: dict[str, Any] = {"status": status, "feedback_at": _now_iso()}
    if status == "snoozed":
        hours = snooze_hours or config.DEFAULT_SNOOZE_HOURS
        update_fields["snooze_until"] = (_now() + timedelta(hours=int(hours))).isoformat()

    db["mentor_log"].update_one(
        {"user_id": user_id, "action_id": action_id},
        {"$set": update_fields},
    )
    invalidate_cache(user_id)
    return {"action_id": action_id, "status": status, **({} if "snooze_until" not in update_fields else {"snooze_until": update_fields["snooze_until"]})}


def on_event(user_id: str, event: str, db: Any | None = None) -> int:
    """Closed-loop reflection when a module saves a new result."""
    invalidate_cache(user_id)
    db = db if db is not None else get_db()
    if db is None:
        return 0

    matching_types = config.EVENT_ACTION_MAP.get(event, set())
    if not matching_types:
        return 0

    open_items = list(db["mentor_log"].find({"user_id": user_id, "status": "open"}, {"_id": 0}))
    matched = [it for it in open_items if it.get("type") in matching_types]
    if not matched:
        return 0

    crs_after_res = crs_service.compute_crs(user_id, db)
    crs_after = crs_after_res.get("crs")
    features_after = {
        k: (v or {}).get("value")
        for k, v in (crs_after_res.get("features") or {}).items()
    }
    now_iso = _now_iso()

    updated = 0
    for it in matched:
        crs_before = it.get("crs_before")
        crs_delta = (crs_after - crs_before) if (crs_after is not None and crs_before is not None) else None
        tf = it.get("target_feature")
        prev_f = (it.get("features_before") or {}).get(tf)
        curr_f = features_after.get(tf)
        feat_delta = round((curr_f - prev_f) * 100, 1) if (curr_f is not None and prev_f is not None) else None

        db["mentor_log"].update_one(
            {"user_id": user_id, "action_id": it["action_id"]},
            {
                "$set": {
                    "status": "done",
                    "completed_at": now_iso,
                    "outcome": {
                        "crs_before": crs_before,
                        "crs_after": crs_after,
                        "crs_delta": crs_delta,
                        "feature_delta": feat_delta,
                        "event": event,
                        "at": now_iso,
                    },
                }
            },
        )
        updated += 1
    return updated


def get_mentor_log(user_id: str, db: Any | None = None, limit: int = 20) -> list[dict[str, Any]]:
    db = db if db is not None else get_db()
    hist = tools.get_action_history(user_id, db, limit=max(1, min(100, int(limit))))
    return hist["items"]


def get_weekly_plan(user_id: str, db: Any | None = None) -> list[dict[str, Any]]:
    db = db if db is not None else get_db()
    obs = tools.build_observation(user_id, db)
    candidates = policy.decide_candidates(obs)
    recent_done = {
        it.get("type")
        for it in ((obs.get("history") or {}).get("items") or [])[:5]
        if it.get("status") == "done"
    }
    plan = []
    for idx, c in enumerate(candidates[:3], start=1):
        plan.append(
            {
                "step": idx,
                "action_id": c["action_id"],
                "type": c["type"],
                "label": c["label"],
                "route": c["route"],
                "expected_gain": c["expected_gain"],
                "reason_codes": c["reason_codes"],
                "done": c["type"] in recent_done,
            }
        )
    return plan


def update_mentor_settings(user_id: str, use_llm: bool | None = None, snooze_hours: int | None = None, db: Any | None = None) -> dict[str, Any]:
    db = db if db is not None else get_db()
    current = {"use_llm": True, "snooze_hours": config.DEFAULT_SNOOZE_HOURS}
    if db is not None:
        user_doc = tools._find_user(db, user_id)
        current.update(user_doc.get("mentor_settings") or {})
        if use_llm is not None:
            current["use_llm"] = bool(use_llm)
        if snooze_hours is not None:
            current["snooze_hours"] = max(1, min(168, int(snooze_hours)))
        user_filter = {"id": user_id}
        if not db["users"].find_one(user_filter, {"_id": 0, "id": 1}):
            user_filter = {"user_id": user_id}
        db["users"].update_one(user_filter, {"$set": {"mentor_settings": current}})
    invalidate_cache(user_id)
    return current

"""Deterministic guard-railed policy for the Mentor Agent."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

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


def _is_suppressed(
    action_type: str,
    target_feature: str,
    current_features: dict[str, Any],
    history_items: list[dict[str, Any]],
) -> bool:
    now = _now()
    curr_val = (current_features.get(target_feature) or {}).get("value")

    for item in history_items:
        if item.get("type") != action_type:
            continue
        status = item.get("status")
        created_dt = _parse_iso(item.get("created_at"))
        snooze_dt = _parse_iso(item.get("snooze_until"))

        if status == "snoozed" and snooze_dt is not None and snooze_dt > now:
            return True

        if status in {"dismissed", "done"} and created_dt is not None:
            age_hours = (now - created_dt).total_seconds() / 3600.0
            if age_hours < config.COOLDOWN_HOURS:
                prev_val = (item.get("features_before") or {}).get(target_feature)
                if curr_val == prev_val:
                    return True
    return False


def _make_candidate(
    action_type: str,
    payload: dict[str, Any],
    reason_codes: list[str],
    expected_gain: float,
    priority_boost: float = 0.0,
) -> dict[str, Any]:
    meta = config.ACTION_META[action_type]
    effort = config.EFFORT_WEIGHTS.get(action_type, 1.0)
    rank_score = round((expected_gain / effort) + priority_boost, 3)
    return {
        "action_id": f"act_{uuid.uuid4().hex[:12]}",
        "type": action_type,
        "payload": payload,
        "reason_codes": reason_codes,
        "target_feature": meta["target_feature"],
        "expected_gain": round(expected_gain, 1),
        "route": meta["route"],
        "label": meta["label"],
        "rank_score": rank_score,
    }


def decide_candidates(obs: dict[str, Any]) -> list[dict[str, Any]]:
    user_state = obs.get("user_state") or {}
    modules = user_state.get("modules") or {}
    crs_data = obs.get("crs") or {}
    features = crs_data.get("features") or {}
    resume = obs.get("resume") or {}
    interview = obs.get("interview") or {}
    roadmap = obs.get("roadmap") or {}
    history_items = (obs.get("history") or {}).get("items") or []

    # 1. Gating rules (strict order)
    if not user_state.get("onboarding_done"):
        return [
            _make_candidate(
                "complete_profile",
                {"missing": "onboarding"},
                ["GATING_ONBOARDING"],
                expected_gain=12.0,
                priority_boost=100.0,
            )
        ]

    if not (modules.get("ats") or {}).get("present"):
        return [
            _make_candidate(
                "fix_resume",
                {"mode": "initial_upload"},
                ["GATING_NO_RESUME"],
                expected_gain=15.0,
                priority_boost=100.0,
            )
        ]

    if not (modules.get("interview") or {}).get("present"):
        return [
            _make_candidate(
                "practice_interview",
                {"focus_dimension": "overall", "category": "mixed"},
                ["GATING_NO_INTERVIEW"],
                expected_gain=15.0,
                priority_boost=100.0,
            )
        ]

    if not (modules.get("skillgap") or {}).get("present"):
        return [
            _make_candidate(
                "update_roadmap",
                {"missing_skills": resume.get("missing_skills") or []},
                ["GATING_NO_SKILLGAP"],
                expected_gain=12.0,
                priority_boost=100.0,
            )
        ]

    # Build candidate pool for non-gating states
    crs_val = crs_data.get("crs")
    avail_core_vals = [
        float(v["value"])
        for k, v in features.items()
        if k in {"ats_score", "answer_quality", "composure", "skill_readiness", "academics"}
        and v.get("available")
        and v.get("value") is not None
    ]
    all_above_60 = bool(avail_core_vals) and all(v >= 0.60 for v in avail_core_vals)

    gain_map: dict[str, float] = {}
    for act in crs_data.get("next_actions") or []:
        feat = act.get("feature")
        if feat:
            gain_map[feat] = float(act.get("potential_gain") or 4.0)

    candidates: list[dict[str, Any]] = []

    # 2. Stalled roadmap (>= 7 days, progress < 100%) outranks everything except gating
    if roadmap.get("has_roadmap") and int(roadmap.get("progress_pct") or 0) < 100 and float(roadmap.get("stalled_days") or 0) >= config.STALLED_ROADMAP_DAYS:
        candidates.append(
            _make_candidate(
                "follow_roadmap",
                {
                    "next_task": roadmap.get("next_task"),
                    "stalled_days": roadmap.get("stalled_days"),
                    "progress_pct": roadmap.get("progress_pct"),
                },
                ["ROADMAP_STALLED"],
                expected_gain=max(6.0, gain_map.get("skill_readiness", 6.0)),
                priority_boost=50.0,
            )
        )

    # 3. High CRS (>= 80 and no feature < 60%) -> explore_jobs or maintain
    if crs_val is not None and crs_val >= 80 and all_above_60:
        if not (modules.get("jobs") or {}).get("present"):
            candidates.append(
                _make_candidate(
                    "explore_jobs",
                    {"target_role": user_state.get("target_role")},
                    ["HIGH_CRS_EXPLORE_JOBS"],
                    expected_gain=2.0,
                    priority_boost=20.0,
                )
            )
        candidates.append(
            _make_candidate(
                "maintain",
                {"crs": crs_val},
                ["HIGH_CRS_MAINTAIN"],
                expected_gain=1.0,
                priority_boost=15.0,
            )
        )

    # 4. Feature-driven candidates ranked by expected_gain / effort
    ats_val = (features.get("ats_score") or {}).get("value")
    if ats_val is not None:
        ats_gain = gain_map.get("ats_score", round(max(0.0, (0.85 - float(ats_val)) * 20.0), 1))
        reasons = ["LOW_ATS"] if float(ats_val) < 0.7 else ["ATS_IMPROVABLE"]
        if (features.get("ats_score") or {}).get("stale"):
            reasons.append("ATS_STALE")
            ats_gain += 1.5
        candidates.append(
            _make_candidate(
                "fix_resume",
                {
                    "ats_score": resume.get("ats_score"),
                    "missing_skills": resume.get("missing_skills") or [],
                    "top_tips": resume.get("top_tips") or [],
                },
                reasons,
                expected_gain=max(1.0, ats_gain),
            )
        )

    aq_val = (features.get("answer_quality") or {}).get("value")
    comp_feat = features.get("composure") or {}
    comp_val = comp_feat.get("value") if comp_feat.get("available") else None
    if aq_val is not None:
        iv_gain = max(
            gain_map.get("answer_quality", round(max(0.0, (0.85 - float(aq_val)) * 20.0), 1)),
            gain_map.get("composure", round(max(0.0, (0.85 - float(comp_val)) * 20.0), 1) if comp_val is not None else 0.0),
        )
        weak_dim = interview.get("weakest_dimension") or "completeness"
        if comp_val is not None and float(comp_val) < float(aq_val) and float(comp_val) < 0.7:
            focus_dim = "composure"
            reasons = ["LOW_COMPOSURE"]
        else:
            focus_dim = weak_dim
            reasons = [f"WEAK_{str(weak_dim).upper()}"]
        if not comp_feat.get("available"):
            reasons.append("MISSING_COMPOSURE")
            iv_gain += 2.0
        if (features.get("answer_quality") or {}).get("stale"):
            reasons.append("INTERVIEW_STALE")
            iv_gain += 1.5
        candidates.append(
            _make_candidate(
                "practice_interview",
                {
                    "focus_dimension": focus_dim,
                    "category": "technical" if focus_dim in {"correctness", "completeness"} else "mixed",
                    "missing_points": interview.get("common_missing_points") or [],
                },
                reasons,
                expected_gain=max(1.0, iv_gain),
            )
        )

    sg_val = (features.get("skill_readiness") or {}).get("value")
    if sg_val is not None:
        sg_gain = gain_map.get("skill_readiness", round(max(0.0, (0.85 - float(sg_val)) * 20.0), 1))
        if roadmap.get("has_roadmap") and int(roadmap.get("progress_pct") or 0) < 100 and int(roadmap.get("tasks_due") or 0) > 0:
            if not any(c["type"] == "follow_roadmap" for c in candidates):
                candidates.append(
                    _make_candidate(
                        "follow_roadmap",
                        {
                            "next_task": roadmap.get("next_task"),
                            "progress_pct": roadmap.get("progress_pct"),
                        },
                        ["SKILL_GAP_ROADMAP"],
                        expected_gain=max(1.0, sg_gain),
                    )
                )
        else:
            candidates.append(
                _make_candidate(
                    "update_roadmap",
                    {"missing_skills": resume.get("missing_skills") or []},
                    ["SKILL_GAP_REFRESH"],
                    expected_gain=max(1.0, sg_gain),
                )
            )

    if not any(c["type"] == "explore_jobs" for c in candidates):
        candidates.append(
            _make_candidate(
                "explore_jobs",
                {"target_role": user_state.get("target_role")},
                ["JOB_DISCOVERY"],
                expected_gain=1.5,
            )
        )

    # Filter out recently dismissed/done/snoozed unless underlying feature changed
    filtered = [
        c
        for c in candidates
        if not _is_suppressed(c["type"], c["target_feature"], features, history_items)
    ]
    active = filtered if filtered else candidates
    active.sort(key=lambda c: c["rank_score"], reverse=True)
    return active[:3]

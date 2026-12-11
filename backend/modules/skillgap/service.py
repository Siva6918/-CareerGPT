"""Module 3: Skill Gap & Personalized Roadmap service."""

from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from llm_client import generate_json
from modules.jobs.engine import get_jobs_index
from modules.resume.scorer import build_role_target, build_track_target
from modules.resume.tracks import get_track_requirements
from modules.skillgap.catalog_loader import get_skill_meta, resolve_resources
from modules.skills.mapper import get_display_name, get_skills_mapper


class WeekWordingSchema(BaseModel):
    week_focus_sentence: str = Field(min_length=5, max_length=220)
    project_idea_text: str = Field(min_length=5, max_length=260)


class RoadmapWordingSchema(BaseModel):
    weeks: list[WeekWordingSchema]


class SkillGapError(Exception):
    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


VALID_ECOSYSTEMS = {"any", "js/ts", "python", "java", "dotnet"}


def _infer_ecosystem(evidence_map: dict[str, str], ratings_low: dict[str, int]) -> str:
    counts = {"js/ts": 0, "python": 0, "java": 0, "dotnet": 0}
    known = set(evidence_map.keys()) | {k for k, v in ratings_low.items() if v >= 1}
    for sk in known:
        eco = get_skill_meta(sk).get("ecosystem", "neutral")
        if eco in counts:
            counts[eco] += 1
    best_eco, best_cnt = max(counts.items(), key=lambda kv: kv[1])
    return best_eco if best_cnt > 0 else "any"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _collect_student_skills(
    user_id: str,
    db: Any,
    resume_id: str | None = None,
) -> tuple[dict[str, str], dict[str, Any] | None]:
    """Return ({lower_skill: evidence_label}, resume_doc)."""
    evidence: dict[str, str] = {}
    resume_doc: dict[str, Any] | None = None

    if db is not None:
        if resume_id:
            resume_doc = db["resumes"].find_one({"id": resume_id, "owner_id": user_id})
            if not resume_doc:
                raise SkillGapError("RESUME_NOT_FOUND", "Resume not found for this account.", 404)
        else:
            candidates = list(db["resumes"].find({"owner_id": user_id}))
            if candidates:
                candidates.sort(key=lambda r: str(r.get("created_at") or r.get("uploaded_at") or ""), reverse=True)
                resume_doc = candidates[0]

        if resume_doc:
            secs = resume_doc.get("sections") or {}
            for sk in resume_doc.get("extracted_skills", []):
                disp = get_display_name(sk)
                found_sec = "Resume"
                for sec_name, sec_text in secs.items():
                    if disp.lower() in str(sec_text).lower() or sk.lower() in str(sec_text).lower():
                        found_sec = f"Resume ({sec_name.title()})"
                        break
                evidence[disp.lower()] = found_sec

        portfolio = db["portfolios"].find_one({"user_id": user_id})
        if portfolio:
            items = ((portfolio.get("sections") or {}).get("skills") or {}).get("items") or []
            for item in items:
                if isinstance(item, str):
                    name = item.strip()
                    tag = "Profile"
                elif isinstance(item, dict):
                    name = str(item.get("name") or item.get("skill") or "").strip()
                    tag = "Self-reported" if item.get("source") == "self-reported" else "Profile"
                else:
                    name, tag = "", "Profile"
                if name:
                    evidence.setdefault(get_display_name(name).lower(), tag)

    return evidence, resume_doc


def _resolve_required_skills(
    target: str | None,
    profile: dict[str, Any] | None,
    db: Any,
    models_dir: str | None = None,
) -> tuple[str, str, list[dict[str, Any]]]:
    """Return (target_id, target_label, [{name, display_name, weight, demand_pct}])."""
    raw = (target or (profile or {}).get("target_role_soc") or "track:full-stack").strip()
    tracks = get_track_requirements(models_dir)

    # 1. Career Track mode
    track_key = raw if raw.startswith("track:") else (f"track:{raw}" if raw in tracks else None)
    if track_key:
        t_obj = build_track_target(track_key, models_dir)
        if t_obj:
            req = []
            for r in t_obj["required_skills"]:
                w = float(r.get("importance") or 0.1)
                req.append({
                    "name": r["name"],
                    "display_name": r.get("display_name") or get_display_name(r["name"]),
                    "weight": w,
                    "demand_pct": round(w * 100),
                })
            return track_key, t_obj["label"], req

    # 2. Job ID mode (from Jobs module "Close the gap")
    if raw.startswith("job:") or raw.isdigit():
        jid = raw.split("job:", 1)[1] if raw.startswith("job:") else raw
        try:
            engine = get_jobs_index(models_dir)
            idx = engine.id_to_idx.get(jid)
            if idx is not None:
                rec = engine.get_record(idx)
                job_skills = engine.extract_job_skills(idx)
                fallback_track = build_track_target("track:sde", models_dir)
                req_map: dict[str, dict[str, Any]] = {}
                for sk in job_skills:
                    low = sk.lower()
                    req_map[low] = {
                        "name": low,
                        "display_name": sk,
                        "weight": 1.0,
                        "demand_pct": 100,
                    }
                if fallback_track:
                    for r in fallback_track["required_skills"][:10]:
                        disp = r.get("display_name") or get_display_name(r["name"])
                        low = disp.lower()
                        if low not in req_map:
                            w = float(r.get("importance") or 0.2)
                            req_map[low] = {
                                "name": r["name"],
                                "display_name": disp,
                                "weight": w,
                                "demand_pct": round(w * 100),
                            }
                label = f"{rec.get('title', 'Job')} @ {rec.get('company', '')}".strip(" @")
                return f"job:{jid}", label, list(req_map.values())
        except Exception:
            pass

    # 3. O*NET SOC mode
    role_obj = build_role_target(raw, db=db, models_dir=models_dir)
    if role_obj and role_obj.get("required_skills"):
        req = []
        for r in role_obj["required_skills"]:
            w = float(r.get("importance") or 1.0)
            req.append({
                "name": r["name"],
                "display_name": r.get("display_name") or get_display_name(r["name"]),
                "weight": w,
                "demand_pct": None,
            })
        return raw, role_obj["label"], req

    # Fallback to Full Stack Developer track
    fb = build_track_target("track:full-stack", models_dir)
    req = [
        {
            "name": r["name"],
            "display_name": r.get("display_name") or get_display_name(r["name"]),
            "weight": float(r.get("importance") or 0.1),
            "demand_pct": round(float(r.get("importance") or 0.1) * 100),
        }
        for r in (fb or {}).get("required_skills", [])
    ]
    return "track:full-stack", (fb or {}).get("label", "Full Stack Developer"), req


def _topo_order_skills(
    missing: list[dict[str, Any]],
    covered_low: set[str],
) -> list[dict[str, Any]]:
    """Order missing skills by priority while ensuring catalog prerequisites appear first."""
    by_low = {m["display_name"].lower(): m for m in missing}
    ordered: list[dict[str, Any]] = []
    placed: set[str] = set(covered_low)
    visiting: set[str] = set()

    def visit(item: dict[str, Any]) -> None:
        key = item["display_name"].lower()
        if key in placed or key in visiting:
            return
        visiting.add(key)
        for pre in item.get("prerequisites", []):
            pre_low = pre.lower()
            if pre_low in by_low and pre_low not in placed:
                visit(by_low[pre_low])
        visiting.discard(key)
        if key not in placed:
            placed.add(key)
            ordered.append(item)

    for m in missing:
        visit(m)
    return ordered


def _build_roadmap(
    ordered_missing: list[dict[str, Any]],
    weeks: int,
    hours_per_week: int,
    user_id: str = "global",
) -> tuple[dict[str, Any], list[dict[str, Any]], str]:
    """Deterministic scheduler: respects prerequisites, weekly hour caps, 15% project reserve, polish task."""
    weeks_out: list[dict[str, Any]] = []
    # Reserve ~15% per week for mini-project (min 1h) and 1h in final week for polish/publish
    skill_queue: list[dict[str, Any]] = [
        {**m, "remaining_hours": int(m["est_hours"])} for m in ordered_missing
    ]
    q_idx = 0

    for w in range(1, weeks + 1):
        proj_hours = max(1, round(hours_per_week * 0.15))
        polish_hours = 1 if (w == weeks and hours_per_week >= 3) else 0
        learn_budget = max(1, hours_per_week - proj_hours - polish_hours)

        week_tasks: list[dict[str, Any]] = []
        used_learn = 0
        week_skills: list[str] = []
        project_idea = "Build a small portfolio project combining this week's skills."

        while q_idx < len(skill_queue) and used_learn < learn_budget:
            item = skill_queue[q_idx]
            take = min(item["remaining_hours"], learn_budget - used_learn)
            if take <= 0:
                break
            meta = get_skill_meta(item["display_name"])
            res_ids = [r["id"] for r in meta.get("resources", [])]
            part_label = ""
            if item["remaining_hours"] < item["est_hours"] or take < item["remaining_hours"]:
                part_label = " (Part)"
            week_tasks.append({
                "id": f"w{w}_t{len(week_tasks) + 1}_{uuid.uuid4().hex[:6]}",
                "type": "learn",
                "skill": item["display_name"],
                "title": f"Learn & practice {item['display_name']}{part_label}",
                "est_hours": take,
                "done": False,
                "resource_ids": res_ids,
                "resources": resolve_resources(res_ids, item["display_name"]),
            })
            if item["display_name"] not in week_skills:
                week_skills.append(item["display_name"])
                if meta.get("projects"):
                    project_idea = meta["projects"][0]
            used_learn += take
            item["remaining_hours"] -= take
            if item["remaining_hours"] <= 0:
                q_idx += 1

        if week_skills:
            focus_skills = ", ".join(week_skills[:3])
            focus = f"Build core fluency in {focus_skills}."
            week_tasks.append({
                "id": f"w{w}_proj_{uuid.uuid4().hex[:6]}",
                "type": "project",
                "skill": week_skills[0],
                "title": f"Mini-project ({week_skills[0]}): {project_idea}",
                "est_hours": proj_hours,
                "done": False,
                "resource_ids": [],
                "resources": [],
            })
        else:
            focus = "Consolidate learned skills and review weak areas."
            proj_hours = 0

        if polish_hours > 0:
            week_tasks.append({
                "id": f"w{w}_polish_{uuid.uuid4().hex[:6]}",
                "type": "review",
                "skill": "Portfolio",
                "title": "Polish & publish: push project to GitHub and update your resume.",
                "est_hours": polish_hours,
                "done": False,
                "resource_ids": [],
                "resources": [],
            })

        total_w_hours = sum(t["est_hours"] for t in week_tasks)
        weeks_out.append({
            "week": w,
            "focus": focus,
            "hours": total_w_hours,
            "project_idea": project_idea,
            "tasks": week_tasks,
        })

    # Optional LLM wording (passes only skill names & catalog project ideas; never adds URLs or skills)
    mode = "template"
    week_summaries = [
        {
            "week": wk["week"],
            "skills": sorted({t["skill"] for t in wk["tasks"] if t["type"] == "learn"}),
            "catalog_project_idea": wk["project_idea"],
        }
        for wk in weeks_out
    ]
    llm_prompt = (
        f"Write a concise, motivating focus sentence and a clear mini-project description for each of the {len(weeks_out)} weeks below.\n"
        "Use ONLY the listed skills and catalog project ideas. Do NOT add URLs, links, or new skills.\n"
        f"Weeks: {week_summaries}"
    )
    parsed_llm, _ = generate_json(
        prompt=llm_prompt,
        schema_model=RoadmapWordingSchema,
        temperature=0.3,
        system="You are a concise CSE career mentor. Return valid JSON matching the schema.",
        user_id=user_id,
    )
    if isinstance(parsed_llm, RoadmapWordingSchema) and len(parsed_llm.weeks) == len(weeks_out):
        mode = "llm"
        for wk, w_text in zip(weeks_out, parsed_llm.weeks):
            wk["focus"] = w_text.week_focus_sentence.strip()
            wk["project_idea"] = w_text.project_idea_text.strip()
            for t in wk["tasks"]:
                if t.get("type") == "project":
                    t["title"] = f"Mini-project ({t['skill']}): {wk['project_idea']}"

    left_over = [
        {
            "name": s["name"],
            "display_name": s["display_name"],
            "est_hours": s["remaining_hours"],
        }
        for s in skill_queue[q_idx:]
        if s["remaining_hours"] > 0
    ]
    total_core_gap_hours = sum(int(m["est_hours"]) for m in ordered_missing)
    planned_learn_hours = sum(
        int(t["est_hours"]) for wk in weeks_out for t in wk["tasks"] if t.get("type") == "learn"
    )
    if total_core_gap_hours > 0:
        cov_plan_pct = min(100, round((planned_learn_hours / total_core_gap_hours) * 100))
        leftover_note = f"Your core gap is about {total_core_gap_hours} hours; this plan covers {cov_plan_pct}% of it."
    else:
        leftover_note = "Your core gap is 0 hours — focus on projects and mock interviews!"
    return {"weeks": weeks_out, "leftover_note": leftover_note}, left_over, mode


def analyze_skillgap(
    user_id: str,
    db: Any,
    resume_id: str | None = None,
    target: str | None = None,
    weeks: int = 4,
    hours_per_week: int = 10,
    self_ratings: dict[str, int] | None = None,
    ecosystem: str | None = None,
    models_dir: str | None = None,
) -> dict[str, Any]:
    evidence_map, resume_doc = _collect_student_skills(user_id, db, resume_id=resume_id)
    profile = db["profiles"].find_one({"user_id": user_id}) if db is not None else None

    target_id, target_label, required = _resolve_required_skills(target, profile, db, models_dir)
    if not required:
        raise SkillGapError("TARGET_NOT_FOUND", "Could not resolve required skills for target.", 404)

    ratings_low = {str(k).strip().lower(): int(v) for k, v in (self_ratings or {}).items()}
    inferred_eco = _infer_ecosystem(evidence_map, ratings_low)
    req_eco = (ecosystem or "").strip().lower()
    active_eco = req_eco if req_eco in VALID_ECOSYSTEMS else inferred_eco

    required_sorted = sorted(required, key=lambda r: float(r.get("weight") or 0.0), reverse=True)
    core_reqs: list[dict[str, Any]] = []
    extended_reqs: list[dict[str, Any]] = []
    for idx, req in enumerate(required_sorted):
        meta = get_skill_meta(req["display_name"])
        sk_eco = meta.get("ecosystem", "neutral")
        competing = active_eco != "any" and sk_eco not in {"neutral", active_eco}
        if idx < 10 and not competing:
            core_reqs.append(req)
        else:
            extended_reqs.append(req)
    if not core_reqs:
        core_reqs = required_sorted[:10]
        extended_reqs = required_sorted[10:]

    covered_skills: list[dict[str, Any]] = []
    missing_skills: list[dict[str, Any]] = []
    nice_to_have_skills: list[dict[str, Any]] = []

    total_weight = 0.0
    covered_weight = 0.0
    covered_low_set: set[str] = set(evidence_map.keys())

    for req in core_reqs:
        disp = req["display_name"]
        low = disp.lower()
        w = float(req["weight"])
        total_weight += w

        in_evidence = low in evidence_map or req["name"].lower() in evidence_map
        default_rating = 2 if in_evidence else 0
        rating = ratings_low.get(low, ratings_low.get(req["name"].lower(), default_rating))
        rating = max(0, min(3, rating))

        if rating >= 2:
            credit = 1.0
        elif rating == 1:
            credit = 0.4
        else:
            credit = 0.0

        covered_weight += w * credit
        if credit >= 1.0:
            ev = evidence_map.get(low) or evidence_map.get(req["name"].lower()) or "Self-reported"
            covered_low_set.add(low)
            covered_skills.append({
                "name": req["name"],
                "display_name": disp,
                "evidence": ev,
                "self_rating": rating,
            })
        else:
            meta = get_skill_meta(disp)
            missing_skills.append({
                "name": req["name"],
                "display_name": disp,
                "category": meta.get("category", "tool"),
                "ecosystem": meta.get("ecosystem", "neutral"),
                "weight": round(w, 4),
                "demand_pct": req.get("demand_pct"),
                "est_hours": int(meta.get("est_hours", 10)),
                "prerequisites": list(meta.get("prerequisites", [])),
                "self_rating": rating,
                "credit": credit,
                "priority": round(w * (1.0 - credit), 4),
            })

    for req in extended_reqs:
        disp = req["display_name"]
        low = disp.lower()
        meta = get_skill_meta(disp)
        is_cov = low in evidence_map or req["name"].lower() in evidence_map or ratings_low.get(low, 0) >= 2
        nice_to_have_skills.append({
            "name": req["name"],
            "display_name": disp,
            "category": meta.get("category", "tool"),
            "ecosystem": meta.get("ecosystem", "neutral"),
            "demand_pct": req.get("demand_pct"),
            "est_hours": int(meta.get("est_hours", 10)),
            "covered": is_cov,
        })

    missing_skills.sort(key=lambda x: x["priority"], reverse=True)
    coverage = (covered_weight / total_weight) if total_weight > 0 else 1.0
    gap_ratio = round(max(0.0, min(1.0, 1.0 - coverage)), 4)
    coverage_pct = round(coverage * 100)

    ordered_missing = _topo_order_skills(missing_skills, covered_low_set)
    roadmap_body, left_over, mode = _build_roadmap(ordered_missing, weeks=weeks, hours_per_week=hours_per_week, user_id=user_id)

    analysis_id = f"sg_{uuid.uuid4().hex[:12]}"
    roadmap_id = f"rm_{uuid.uuid4().hex[:12]}"
    now = _now_iso()

    all_tasks = [t for wk in roadmap_body["weeks"] for t in wk["tasks"]]
    roadmap_doc = {
        "roadmap_id": roadmap_id,
        "analysis_id": analysis_id,
        "owner_id": user_id,
        "target": target_id,
        "target_label": target_label,
        "weeks_count": weeks,
        "hours_per_week": hours_per_week,
        "weeks": roadmap_body["weeks"],
        "leftover_note": roadmap_body["leftover_note"],
        "left_over": left_over,
        "progress_pct": 0,
        "done_count": 0,
        "total_tasks": len(all_tasks),
        "mode": mode,
        "created_at": now,
    }
    analysis_doc = {
        "analysis_id": analysis_id,
        "roadmap_id": roadmap_id,
        "owner_id": user_id,
        "resume_id": (resume_doc.get("id") or resume_doc.get("resume_id")) if resume_doc else None,
        "target": target_id,
        "target_label": target_label,
        "covered_skills": covered_skills,
        "missing_skills": missing_skills,
        "nice_to_have_skills": nice_to_have_skills,
        "ecosystem": active_eco,
        "inferred_ecosystem": inferred_eco,
        "gap_ratio": gap_ratio,
        "coverage_pct": coverage_pct,
        "self_ratings": ratings_low,
        "left_over": left_over,
        "mode": mode,
        "created_at": now,
    }

    if db is not None:
        db["roadmaps"].insert_one(roadmap_doc)
        db["skillgap_analyses"].insert_one(analysis_doc)
        db["users"].update_one(
            {"id": user_id},
            {
                "$set": {
                    "latest_scores.skillgap": {
                        "gap_ratio": gap_ratio,
                        "coverage_pct": coverage_pct,
                        "target_label": target_label,
                        "at": now,
                    },
                    "latest_scores.roadmap_progress": {"pct": 0, "at": now},
                }
            },
        )
        try:
            from modules.crs.service import recompute_and_store

            recompute_and_store(user_id, db)
        except Exception:
            pass
        try:
            from modules.mentor.service import on_event

            on_event(user_id, "skillgap", db)
        except Exception:
            pass

    return {
        "analysis_id": analysis_id,
        "roadmap_id": roadmap_id,
        "target": target_id,
        "target_label": target_label,
        "has_profile_skills": bool(evidence_map),
        "covered_skills": covered_skills,
        "missing_skills": missing_skills,
        "nice_to_have_skills": nice_to_have_skills,
        "ecosystem": active_eco,
        "inferred_ecosystem": inferred_eco,
        "gap_ratio": gap_ratio,
        "coverage_pct": coverage_pct,
        "roadmap": {
            "roadmap_id": roadmap_id,
            "weeks_count": weeks,
            "hours_per_week": hours_per_week,
            "weeks": roadmap_body["weeks"],
            "leftover_note": roadmap_body["leftover_note"],
            "progress_pct": 0,
            "done_count": 0,
            "total_tasks": len(all_tasks),
        },
        "left_over": left_over,
        "mode": mode,
    }


def get_latest_skillgap(user_id: str, db: Any) -> dict[str, Any] | None:
    if db is None:
        return None
    analyses = list(db["skillgap_analyses"].find({"owner_id": user_id}))
    if not analyses:
        return None
    analyses.sort(key=lambda a: str(a.get("created_at") or ""), reverse=True)
    latest = analyses[0]
    rm = db["roadmaps"].find_one({"roadmap_id": latest["roadmap_id"], "owner_id": user_id})
    if not rm:
        return None
    return {
        "analysis_id": latest["analysis_id"],
        "roadmap_id": rm["roadmap_id"],
        "target": latest["target"],
        "target_label": latest["target_label"],
        "covered_skills": latest["covered_skills"],
        "missing_skills": latest["missing_skills"],
        "nice_to_have_skills": latest.get("nice_to_have_skills", []),
        "ecosystem": latest.get("ecosystem", "any"),
        "inferred_ecosystem": latest.get("inferred_ecosystem", "any"),
        "gap_ratio": latest["gap_ratio"],
        "coverage_pct": latest["coverage_pct"],
        "roadmap": {
            "roadmap_id": rm["roadmap_id"],
            "weeks_count": rm["weeks_count"],
            "hours_per_week": rm["hours_per_week"],
            "weeks": rm["weeks"],
            "leftover_note": rm.get("leftover_note", ""),
            "progress_pct": rm.get("progress_pct", 0),
            "done_count": rm.get("done_count", 0),
            "total_tasks": rm.get("total_tasks", 0),
        },
        "left_over": latest.get("left_over", []),
        "mode": latest.get("mode", "template"),
    }


def toggle_roadmap_task(
    user_id: str,
    roadmap_id: str,
    task_id: str,
    done: bool,
    db: Any,
) -> dict[str, Any]:
    if db is None:
        raise SkillGapError("DB_UNAVAILABLE", "Database unavailable.", 503)
    rm = db["roadmaps"].find_one({"roadmap_id": roadmap_id, "owner_id": user_id})
    if not rm:
        raise SkillGapError("ROADMAP_NOT_FOUND", "Roadmap not found.", 404)

    found = False
    total = 0
    done_cnt = 0
    weeks = rm.get("weeks", [])
    for wk in weeks:
        for t in wk.get("tasks", []):
            total += 1
            if t["id"] == task_id:
                t["done"] = bool(done)
                found = True
            if t.get("done"):
                done_cnt += 1

    if not found:
        raise SkillGapError("TASK_NOT_FOUND", "Task not found in roadmap.", 404)

    pct = round((done_cnt / total) * 100) if total > 0 else 0
    now = _now_iso()
    db["roadmaps"].update_one(
        {"roadmap_id": roadmap_id, "owner_id": user_id},
        {"$set": {"weeks": weeks, "progress_pct": pct, "done_count": done_cnt, "total_tasks": total}},
    )
    db["users"].update_one(
        {"id": user_id},
        {"$set": {"latest_scores.roadmap_progress": {"pct": pct, "at": now}}},
    )
    try:
        from modules.mentor.service import on_event

        on_event(user_id, "roadmap_progress", db)
    except Exception:
        pass
    return {"roadmap_id": roadmap_id, "task_id": task_id, "done": bool(done), "progress_pct": pct, "done_count": done_cnt, "total_tasks": total}


def mark_skill_learned(
    user_id: str,
    skill: str,
    db: Any,
    models_dir: str | None = None,
) -> dict[str, Any]:
    if db is None:
        raise SkillGapError("DB_UNAVAILABLE", "Database unavailable.", 503)
    disp = get_display_name(skill.strip())
    if not disp:
        raise SkillGapError("VALIDATION_ERROR", "Skill name is required.", 400)

    port = db["portfolios"].find_one({"user_id": user_id}) or {"user_id": user_id, "sections": {}}
    sections = port.get("sections") or {}
    skills_sec = sections.get("skills") or {"items": [], "public": True}
    items = list(skills_sec.get("items") or [])

    existing_low = {
        (it.get("name") or it.get("skill") or "" if isinstance(it, dict) else str(it)).strip().lower()
        for it in items
    }
    added = False
    if disp.lower() not in existing_low:
        items.append({"name": disp, "category": "Tools", "source": "self-reported"})
        added = True
    skills_sec["items"] = items
    sections["skills"] = skills_sec
    db["portfolios"].update_one({"user_id": user_id}, {"$set": {"sections": sections}}, upsert=True)

    # Recompute latest analysis if present
    analyses = list(db["skillgap_analyses"].find({"owner_id": user_id}))
    updated = None
    if analyses:
        analyses.sort(key=lambda a: str(a.get("created_at") or ""), reverse=True)
        latest = analyses[0]
        rm = db["roadmaps"].find_one({"roadmap_id": latest["roadmap_id"], "owner_id": user_id}) or {}
        updated = analyze_skillgap(
            user_id=user_id,
            db=db,
            resume_id=latest.get("resume_id"),
            target=latest.get("target"),
            weeks=int(rm.get("weeks_count", 4)),
            hours_per_week=int(rm.get("hours_per_week", 10)),
            self_ratings=latest.get("self_ratings") or {},
            models_dir=models_dir,
        )

    return {"added": added, "skill": disp, "analysis": updated}


def regenerate_roadmap(
    user_id: str,
    roadmap_id: str,
    weeks: int | None,
    hours_per_week: int | None,
    db: Any,
    models_dir: str | None = None,
) -> dict[str, Any]:
    if db is None:
        raise SkillGapError("DB_UNAVAILABLE", "Database unavailable.", 503)
    rm = db["roadmaps"].find_one({"roadmap_id": roadmap_id, "owner_id": user_id})
    if not rm:
        raise SkillGapError("ROADMAP_NOT_FOUND", "Roadmap not found.", 404)
    analysis = db["skillgap_analyses"].find_one({"analysis_id": rm["analysis_id"], "owner_id": user_id})
    if not analysis:
        raise SkillGapError("ANALYSIS_NOT_FOUND", "Analysis not found.", 404)

    return analyze_skillgap(
        user_id=user_id,
        db=db,
        resume_id=analysis.get("resume_id"),
        target=analysis.get("target"),
        weeks=weeks or int(rm.get("weeks_count", 4)),
        hours_per_week=hours_per_week or int(rm.get("hours_per_week", 10)),
        self_ratings=analysis.get("self_ratings") or {},
        models_dir=models_dir,
    )

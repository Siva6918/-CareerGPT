"""Module 2: Mock Interview session lifecycle, judge, emotion aggregation, and reports."""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from modules.interview.composure import session_composure
from modules.interview.judge import score_answer
from modules.interview.questions import (
    build_session_plan,
    generate_follow_up_question,
    generate_interview_question,
)
from modules.resume.tracks import get_track_requirements
from modules.skills.mapper import get_display_name

FRIENDLY_EXPRESSION_LABELS: dict[str, str] = {
    "happy": "Positive",
    "neutral": "Calm",
    "surprise": "Surprised",
    "sad": "Low",
    "fear": "Nervous",
    "angry": "Tense",
    "disgust": "Uncomfortable",
}

EXPRESSION_ADVISORY_NOTE = (
    "Estimated by a model trained on a public dataset; accuracy is about 68% overall "
    "and lower for nervous faces. It is advisory only."
)

SESSION_TIMEOUT_MINUTES = 60
MAX_STORED_SESSIONS = 20


class InterviewError(Exception):
    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat()


def _is_expired(last_iso: str | None) -> bool:
    if not last_iso:
        return True
    try:
        dt = datetime.fromisoformat(last_iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (_now() - dt) > timedelta(minutes=SESSION_TIMEOUT_MINUTES)
    except Exception:
        return True


def _resolve_role_title(target: str | None, profile: dict[str, Any] | None, db: Any, models_dir: str | None) -> str:
    raw = (target or (profile or {}).get("target_role_soc") or "").strip()
    tracks = get_track_requirements(models_dir)
    if raw.startswith("track:"):
        tid = raw.split("track:", 1)[1]
        if tid in tracks:
            return tracks[tid]["track"]
    elif raw in tracks:
        return tracks[raw]["track"]
    if raw and db is not None:
        role = db["onet_roles"].find_one({"soc_code": raw}, {"_id": 0, "title": 1})
        if role and role.get("title"):
            return str(role["title"])
    return str((profile or {}).get("target_role_title") or "Software Developer")


def _gather_student_context(
    user_id: str,
    db: Any,
    role_title: str = "",
    models_dir: str | None = None,
) -> dict[str, Any]:
    skills: list[str] = []
    missing: list[str] = []
    weak_topics: list[str] = []
    prior_asked: list[str] = []
    role_core_skills: list[str] = []

    tracks = get_track_requirements(models_dir)
    low_role = (role_title or "").lower()
    for tdata in tracks.values():
        if (tdata.get("track") or "").lower() == low_role:
            role_core_skills = [s.get("display_name") or s.get("name") for s in tdata.get("skills", [])[:10] if s.get("name")]
            break

    if db is None:
        return {
            "skills": skills,
            "missing": missing,
            "weak_topics": weak_topics,
            "prior_asked": prior_asked,
            "role_core_skills": role_core_skills,
        }

    resumes = list(db["resumes"].find({"owner_id": user_id}))
    if resumes:
        resumes.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        skills.extend(get_display_name(s) for s in resumes[0].get("extracted_skills", []))

    port = db["portfolios"].find_one({"user_id": user_id})
    if port:
        items = ((port.get("sections") or {}).get("skills") or {}).get("items") or []
        for it in items:
            nm = it.get("name") or it.get("skill") if isinstance(it, dict) else str(it)
            if nm and nm not in skills:
                skills.append(str(nm))

    sg = list(db["skillgap_analyses"].find({"owner_id": user_id}))
    if sg:
        sg.sort(key=lambda a: str(a.get("created_at") or ""), reverse=True)
        core_missing = [
            m.get("display_name") or m.get("name")
            for m in sg[0].get("missing_skills", [])
            if str(m.get("tier") or "CORE").upper() == "CORE"
        ]
        missing = (core_missing or [m.get("display_name") or m.get("name") for m in sg[0].get("missing_skills", [])])[:5]

    reps = list(db["interview_reports"].find({"owner_id": user_id}))
    reps.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
    for rep in reps[:3]:
        for pq in rep.get("per_question") or []:
            for mp in pq.get("missing_points") or []:
                if mp and mp not in weak_topics:
                    weak_topics.append(str(mp))
            if len(weak_topics) >= 5:
                break

    past_sess = list(db["interview_sessions"].find({"owner_id": user_id}))
    past_sess.sort(key=lambda s: str(s.get("created_at") or ""), reverse=True)
    for ps in past_sess[:3]:
        for q in ps.get("questions") or []:
            qt = str(q.get("text") or "").strip()
            if qt and qt not in prior_asked:
                prior_asked.append(qt)

    return {
        "skills": skills[:15],
        "missing": missing,
        "weak_topics": weak_topics[:5],
        "prior_asked": prior_asked[:15],
        "role_core_skills": role_core_skills,
    }


def _public_question(q: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": q["id"],
        "text": q["text"],
        "category": q["category"],
        "difficulty": q["difficulty"],
        "follow_up_of": q.get("follow_up_of"),
        "skill_tag": q.get("skill_tag", ""),
        "reason": q.get("reason", ""),
    }


def start_interview(
    user_id: str,
    db: Any,
    target: str | None = None,
    interview_type: str = "mixed",
    num_questions: int = 5,
    difficulty_start: int = 1,
    mode: str = "video_audio",
    focus_area: str | None = None,
    models_dir: str | None = None,
) -> dict[str, Any]:
    profile = db["profiles"].find_one({"user_id": user_id}) if db is not None else None
    consent_ok = bool((profile or {}).get("consent_camera_mic", False))
    if mode in {"video_audio", "audio_only"} and not consent_ok:
        raise InterviewError(
            "CONSENT_REQUIRED",
            "Camera and microphone consent from onboarding is required for video/audio interviews.",
            403,
        )

    if db is not None:
        existing_active = list(db["interview_sessions"].find({"owner_id": user_id, "status": "active"}))
        for sess in existing_active:
            if _is_expired(sess.get("last_activity_at")):
                db["interview_sessions"].update_one(
                    {"session_id": sess["session_id"], "owner_id": user_id},
                    {"$set": {"status": "expired"}},
                )
            else:
                raise InterviewError(
                    "ACTIVE_SESSION_EXISTS",
                    "You already have an active interview session. Finish or delete it before starting a new one.",
                    409,
                )

    role_title = _resolve_role_title(target, profile, db, models_dir)
    ctx = _gather_student_context(user_id, db, role_title=role_title, models_dir=models_dir)
    student_skills = ctx["skills"]
    missing_skills = ctx["missing"]
    weak_topics = ctx["weak_topics"]
    prior_asked = ctx["prior_asked"]
    role_core_skills = ctx["role_core_skills"]

    plan = build_session_plan(
        role_title=role_title,
        role_core_skills=role_core_skills,
        student_skills=student_skills,
        missing_skills=missing_skills,
        weak_topics=weak_topics,
        num_questions=num_questions,
        interview_type=interview_type,
    )

    q1, q_src, q_meta = generate_interview_question(
        role_title=role_title,
        student_skills=student_skills,
        missing_skills=missing_skills,
        interview_type=interview_type,
        difficulty=difficulty_start,
        asked_questions=prior_asked,
        focus_area=focus_area,
        user_id=user_id,
        weak_topics=weak_topics,
        plan_slot=plan[0] if plan else None,
    )

    session_id = f"int_{uuid.uuid4().hex[:12]}"
    now = _now_iso()
    session_doc = {
        "session_id": session_id,
        "owner_id": user_id,
        "status": "active",
        "mode": mode,
        "role_title": role_title,
        "interview_type": interview_type,
        "num_questions": num_questions,
        "current_difficulty": difficulty_start,
        "focus_area": focus_area,
        "student_skills": student_skills,
        "missing_skills": missing_skills,
        "weak_topics": weak_topics,
        "prior_asked": prior_asked,
        "plan": plan,
        "question_source": q_src,
        "question_source_reason": q_meta.get("fallback_reason") if q_src == "emergency" else None,
        "questions": [q1],
        "answers": [],
        "emotion_frames": [],
        "created_at": now,
        "last_activity_at": now,
    }
    if db is not None:
        db["interview_sessions"].insert_one(session_doc)

    return {
        "session_id": session_id,
        "question": _public_question(q1),
        "total": num_questions,
        "consent_ok": consent_ok,
        "mode": mode,
        "question_source": q_src,
        "question_source_reason": session_doc["question_source_reason"],
    }


def submit_answer(
    user_id: str,
    db: Any,
    session_id: str,
    question_id: str,
    transcript: str,
    skipped: bool = False,
    models_dir: str | None = None,
) -> dict[str, Any]:
    if db is None:
        raise InterviewError("DB_UNAVAILABLE", "Database unavailable.", 503)
    sess = db["interview_sessions"].find_one({"session_id": session_id, "owner_id": user_id})
    if not sess:
        raise InterviewError("SESSION_NOT_FOUND", "Interview session not found.", 404)
    if sess.get("status") != "active":
        raise InterviewError("SESSION_CLOSED", "Interview session is no longer active.", 400)
    if _is_expired(sess.get("last_activity_at")):
        db["interview_sessions"].update_one(
            {"session_id": session_id, "owner_id": user_id},
            {"$set": {"status": "expired"}},
        )
        raise InterviewError("SESSION_EXPIRED", "Interview session expired due to inactivity.", 400)

    questions = list(sess.get("questions", []))
    answers = list(sess.get("answers", []))
    target_q = next((q for q in questions if q["id"] == question_id), None)
    if target_q is None:
        raise InterviewError("QUESTION_NOT_FOUND", "Question not found in this session.", 404)
    if any(a["question_id"] == question_id for a in answers):
        raise InterviewError("ALREADY_ANSWERED", "This question has already been answered.", 400)

    prefetch_future = None
    base_done_after = sum(1 for a in answers if not a.get("follow_up_of")) + (0 if target_q.get("follow_up_of") else 1)
    will_need_base_next = base_done_after < int(sess.get("num_questions", 5))
    plan = list(sess.get("plan") or [])
    next_slot = plan[base_done_after] if base_done_after < len(plan) else None
    all_asked = list(sess.get("prior_asked") or []) + [q["text"] for q in questions]

    if not skipped and will_need_base_next:
        from concurrent.futures import ThreadPoolExecutor

        _pool = ThreadPoolExecutor(max_workers=1)
        prefetch_future = _pool.submit(
            generate_interview_question,
            role_title=sess.get("role_title", "Software Developer"),
            student_skills=sess.get("student_skills", []),
            missing_skills=sess.get("missing_skills", []),
            interview_type=sess.get("interview_type", "mixed"),
            difficulty=int(sess.get("current_difficulty", 1)),
            asked_questions=all_asked,
            focus_area=sess.get("focus_area"),
            user_id=user_id,
            weak_topics=sess.get("weak_topics", []),
            plan_slot=next_slot,
        )
        _pool.shutdown(wait=False)

    if skipped:
        judged = {
            "rubric": {"correctness": 0, "completeness": 0, "relevance": 0, "clarity": 0},
            "covered_points": [],
            "missing_points": list(target_q.get("expected_points", [])),
            "feedback": "Question skipped.",
            "scoring_mode": "skipped",
            "provider": "rule",
            "model": "skipped",
            "prompt_version": "judge_v1",
            "latency_ms": 0.0,
        }
    else:
        judged = score_answer(
            question=target_q["text"],
            expected_points=target_q.get("expected_points", []),
            transcript=transcript,
            user_id=user_id,
            models_dir=models_dir,
        )

    answers.append({
        "question_id": question_id,
        "question": target_q["text"],
        "category": target_q["category"],
        "skill_tag": target_q.get("skill_tag", ""),
        "reason": target_q.get("reason", ""),
        "difficulty": target_q["difficulty"],
        "follow_up_of": target_q.get("follow_up_of"),
        "skipped": bool(skipped),
        "transcript": "" if skipped else transcript.strip(),
        "rubric": judged["rubric"],
        "expected_points": list(target_q.get("expected_points") or []),
        "covered_points": judged["covered_points"],
        "missing_points": judged["missing_points"],
        "feedback": judged["feedback"],
        "scoring_mode": judged["scoring_mode"],
        "provider": judged["provider"],
        "model": judged["model"],
        "prompt_version": judged["prompt_version"],
        "latency_ms": judged["latency_ms"],
        "answered_at": _now_iso(),
    })

    # Adaptive difficulty
    mean_r = sum(judged["rubric"].values()) / 4.0
    curr_diff = int(sess.get("current_difficulty", 1))
    if mean_r >= 7.0:
        next_diff = min(3, curr_diff + 1)
    elif mean_r <= 4.0:
        next_diff = max(1, curr_diff - 1)
    else:
        next_diff = curr_diff

    next_q_pub = None
    q_src = sess.get("question_source", "llm")

    # Optional follow-up (technical questions only, completeness < 5, no existing follow-up)
    follow_ups_on = os.getenv("FOLLOW_UPS", "true").strip().lower() == "true"
    already_followed = any(q.get("follow_up_of") == question_id for q in questions)
    if (
        follow_ups_on
        and not skipped
        and target_q.get("category") != "hr"
        and not target_q.get("follow_up_of")
        and not already_followed
        and judged["rubric"]["completeness"] < 5
        and judged["missing_points"]
    ):
        fu = generate_follow_up_question(
            role_title=sess.get("role_title", "Software Developer"),
            parent_question_id=question_id,
            parent_question_text=target_q["text"],
            missing_points=judged["missing_points"],
            transcript=transcript,
            user_id=user_id,
        )
        if fu is not None:
            questions.append(fu)
            next_q_pub = _public_question(fu)

    base_answered_count = sum(1 for a in answers if not a.get("follow_up_of"))
    if next_q_pub is None and base_answered_count < int(sess.get("num_questions", 5)):
        if prefetch_future is not None:
            nq, nq_src, _ = prefetch_future.result()
        else:
            asked_texts = list(sess.get("prior_asked") or []) + [q["text"] for q in questions]
            nq, nq_src, _ = generate_interview_question(
                role_title=sess.get("role_title", "Software Developer"),
                student_skills=sess.get("student_skills", []),
                missing_skills=sess.get("missing_skills", []),
                interview_type=sess.get("interview_type", "mixed"),
                difficulty=next_diff,
                asked_questions=asked_texts,
                focus_area=sess.get("focus_area"),
                user_id=user_id,
                weak_topics=sess.get("weak_topics", []),
                plan_slot=next_slot,
            )
        questions.append(nq)
        next_q_pub = _public_question(nq)
        if nq_src == "emergency":
            q_src = "emergency"

    db["interview_sessions"].update_one(
        {"session_id": session_id, "owner_id": user_id},
        {
            "$set": {
                "questions": questions,
                "answers": answers,
                "current_difficulty": next_diff,
                "question_source": q_src,
                "last_activity_at": _now_iso(),
            }
        },
    )

    return {
        "rubric": judged["rubric"],
        "expected_points": list(target_q.get("expected_points") or []),
        "covered_points": judged["covered_points"],
        "missing_points": judged["missing_points"],
        "feedback": judged["feedback"],
        "scoring_mode": judged["scoring_mode"],
        "next_question": next_q_pub,
    }


def append_emotion_frame(session_id: str, owner_id: str, db: Any, ts: float, label: str, probs: dict[str, float]) -> None:
    if db is None:
        return
    sess = db["interview_sessions"].find_one({"session_id": session_id, "owner_id": owner_id})
    if not sess or sess.get("status") != "active":
        return
    frames = list(sess.get("emotion_frames", []))
    frames.append({"ts": ts, "label": label, "probs": probs})
    db["interview_sessions"].update_one(
        {"session_id": session_id, "owner_id": owner_id},
        {"$set": {"emotion_frames": frames, "last_activity_at": _now_iso()}},
    )


def finish_interview(user_id: str, db: Any, session_id: str) -> dict[str, Any]:
    if db is None:
        raise InterviewError("DB_UNAVAILABLE", "Database unavailable.", 503)
    sess = db["interview_sessions"].find_one({"session_id": session_id, "owner_id": user_id})
    if not sess:
        raise InterviewError("SESSION_NOT_FOUND", "Interview session not found.", 404)

    answers = list(sess.get("answers", []))
    non_fallback = [a for a in answers if a.get("scoring_mode") != "fallback"]
    estimated = False
    if non_fallback:
        scored_pool = non_fallback
    else:
        scored_pool = answers
        estimated = bool(answers)

    dims = ("correctness", "completeness", "relevance", "clarity")
    if scored_pool:
        dim_means = {
            d: round(sum(float(a["rubric"][d]) for a in scored_pool) / len(scored_pool), 2)
            for d in dims
        }
        answer_quality = round((sum(dim_means.values()) / 4.0) * 10.0, 1)
    else:
        dim_means = {d: 0.0 for d in dims}
        answer_quality = 0.0

    raw_frames = list(sess.get("emotion_frames", []))
    comp_res = session_composure([f["probs"] for f in raw_frames if isinstance(f.get("probs"), dict)])
    composure = comp_res["composure"]
    emotion_summary = comp_res["emotion_summary"]

    overall_shares = sorted(
        [
            {
                "raw": lbl,
                "friendly": FRIENDLY_EXPRESSION_LABELS.get(lbl, lbl.title()),
                "pct": round(float(pct), 1),
            }
            for lbl, pct in emotion_summary.items()
            if float(pct) > 0
        ],
        key=lambda x: x["pct"],
        reverse=True,
    )
    per_q_lines: list[str] = []
    if raw_frames and answers:
        n_q = len(answers)
        chunk = max(1, len(raw_frames) // n_q)
        for idx in range(n_q):
            seg = raw_frames[idx * chunk : (idx + 1) * chunk if idx < n_q - 1 else len(raw_frames)]
            if not seg:
                continue
            mid = max(1, len(seg) // 2)
            first_lbl = max(
                {f.get("label", "neutral") for f in seg[:mid]},
                key=lambda k: sum(1 for f in seg[:mid] if f.get("label") == k),
            )
            second_lbl = max(
                {f.get("label", "neutral") for f in seg[mid:]},
                key=lambda k: sum(1 for f in seg[mid:] if f.get("label") == k),
            ) if seg[mid:] else first_lbl
            f1 = FRIENDLY_EXPRESSION_LABELS.get(first_lbl, "Calm")
            f2 = FRIENDLY_EXPRESSION_LABELS.get(second_lbl, "Calm")
            if f1 == f2:
                per_q_lines.append(f"Q{idx + 1}: Mostly {f1} throughout")
            else:
                per_q_lines.append(f"Q{idx + 1}: {f1} at the start, {f2.lower()} in the second half")

    expression_summary_text = {
        "overall_shares": overall_shares,
        "per_question": per_q_lines,
        "composure_score": composure,
        "advisory_note": EXPRESSION_ADVISORY_NOTE,
    }

    report_id = f"rep_{uuid.uuid4().hex[:12]}"
    now = _now_iso()
    report_doc = {
        "report_id": report_id,
        "session_id": session_id,
        "owner_id": user_id,
        "role_title": sess.get("role_title"),
        "interview_type": sess.get("interview_type"),
        "mode": sess.get("mode"),
        "question_source": sess.get("question_source", "llm"),
        "answer_quality": answer_quality,
        "estimated": estimated,
        "dimension_means": dim_means,
        "composure": composure,
        "emotion_summary": emotion_summary,
        "expression_summary_text": expression_summary_text,
        "emotion_timeline": [{"ts": f["ts"], "label": f["label"], "probs": f["probs"]} for f in raw_frames],
        "per_question": answers,
        "created_at": now,
    }
    db["interview_reports"].insert_one(report_doc)
    db["interview_sessions"].update_one(
        {"session_id": session_id, "owner_id": user_id},
        {"$set": {"status": "finished", "report_id": report_id, "last_activity_at": now}},
    )

    # Keep 20 latest sessions per user
    all_sess = list(db["interview_sessions"].find({"owner_id": user_id}))
    if len(all_sess) > MAX_STORED_SESSIONS:
        all_sess.sort(key=lambda s: str(s.get("created_at") or ""), reverse=True)
        for old in all_sess[MAX_STORED_SESSIONS:]:
            delete_session(user_id, db, old["session_id"])

    db["users"].update_one(
        {"id": user_id},
        {
            "$set": {
                "latest_scores.interview": {
                    "answer_quality": answer_quality,
                    "dimension_means": dim_means,
                    "composure": composure,
                    "at": now,
                    "session_id": session_id,
                    "report_id": report_id,
                }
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

        on_event(user_id, "interview", db)
    except Exception:
        pass

    return {
        "report_id": report_id,
        "session_id": session_id,
        "answer_quality": answer_quality,
        "estimated": estimated,
        "dimension_means": dim_means,
        "composure": composure,
        "emotion_summary": emotion_summary,
        "emotion_timeline": report_doc["emotion_timeline"],
        "per_question": answers,
    }


def list_sessions(user_id: str, db: Any) -> list[dict[str, Any]]:
    if db is None:
        return []
    rows = list(db["interview_sessions"].find({"owner_id": user_id}))
    rows.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
    out = []
    for r in rows[:MAX_STORED_SESSIONS]:
        rep = db["interview_reports"].find_one({"session_id": r["session_id"], "owner_id": user_id})
        out.append({
            "session_id": r["session_id"],
            "report_id": r.get("report_id") or (rep.get("report_id") if rep else None),
            "status": r.get("status"),
            "role_title": r.get("role_title"),
            "interview_type": r.get("interview_type"),
            "mode": r.get("mode"),
            "questions_answered": len(r.get("answers", [])),
            "num_questions": r.get("num_questions"),
            "answer_quality": rep.get("answer_quality") if rep else None,
            "composure": rep.get("composure") if rep else None,
            "created_at": r.get("created_at"),
        })
    return out


def get_report(user_id: str, db: Any, report_id: str) -> dict[str, Any] | None:
    if db is None:
        return None
    rep = db["interview_reports"].find_one({"report_id": report_id, "owner_id": user_id}, {"_id": 0})
    return rep


def delete_session(user_id: str, db: Any, session_id: str) -> bool:
    if db is None:
        return False
    sess = db["interview_sessions"].find_one({"session_id": session_id, "owner_id": user_id})
    if not sess:
        return False
    db["interview_sessions"].delete_one({"session_id": session_id, "owner_id": user_id})
    db["interview_reports"].delete_one({"session_id": session_id, "owner_id": user_id})
    return True

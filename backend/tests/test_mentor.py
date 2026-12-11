"""Unit, guardrail, closed-loop, and API tests for the Mentor Agent."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import llm_client
from app import create_app
from modules.mentor import config as mentor_config
from modules.mentor import policy, routes as mentor_routes, service as mentor_service
from tests.test_smoke import FakeDB


@pytest.fixture
def fake_db():
    db = FakeDB()
    mentor_service._DECISION_CACHE.clear()
    mentor_routes._MENTOR_CALLS.clear()
    return db


@pytest.fixture
def client(fake_db):
    app = create_app({"TESTING": True, "JWT_SECRET_KEY": "test-mentor-secret-key-min-32-bytes!", "TEST_DB": fake_db})
    return app.test_client()


def _register(client, email="mentor_user@example.com"):
    res = client.post(
        "/api/auth/register",
        json={"name": "Mentor Student", "email": email, "password": "Password123!"},
    )
    assert res.status_code == 201
    data = res.get_json()
    return data["user"]["id"], {"Authorization": f"Bearer {data['token']}"}


def _make_obs(
    *,
    onboarding_done: bool = True,
    has_ats: bool = True,
    has_iv: bool = True,
    has_sg: bool = True,
    has_jobs: bool = False,
    ats_val: float = 0.78,
    ats_stale: bool = False,
    aq_val: float = 0.78,
    comp_val: float | None = 0.80,
    sg_val: float = 0.75,
    acad_val: float = 0.85,
    crs: int | None = 78,
    weakest_dim: str = "completeness",
    roadmap_pct: int = 80,
    stalled_days: float = 1.0,
    history_items: list[dict] | None = None,
) -> dict:
    return {
        "user_state": {
            "onboarding_done": onboarding_done,
            "target_role": "Full Stack Developer",
            "modules": {
                "ats": {"present": has_ats, "age_days": 40.0 if ats_stale else 1.0},
                "interview": {"present": has_iv, "age_days": 1.0},
                "skillgap": {"present": has_sg, "age_days": 1.0},
                "roadmap": {"present": has_sg, "age_days": stalled_days},
                "jobs": {"present": has_jobs, "age_days": 1.0 if has_jobs else None},
            },
            "mentor_settings": {"use_llm": True, "snooze_hours": 24},
        },
        "crs": {
            "crs": crs,
            "band": "Getting ready" if (crs or 0) >= 60 else "Building",
            "features": {
                "ats_score": {"value": ats_val if has_ats else None, "available": has_ats, "stale": ats_stale},
                "answer_quality": {"value": aq_val if has_iv else None, "available": has_iv, "stale": False},
                "composure": {"value": comp_val if (has_iv and comp_val is not None) else None, "available": has_iv and comp_val is not None, "stale": False},
                "skill_readiness": {"value": sg_val if has_sg else None, "available": has_sg, "stale": False},
                "academics": {"value": acad_val if onboarding_done else None, "available": onboarding_done, "stale": False},
            },
            "next_actions": [],
        },
        "resume": {"present": has_ats, "ats_score": round(ats_val * 100) if has_ats else None, "missing_skills": ["docker"], "top_tips": ["Add metrics"]},
        "interview": {"present": has_iv, "weakest_dimension": weakest_dim, "common_missing_points": ["edge cases"], "composure": round(comp_val * 100) if comp_val is not None else None},
        "roadmap": {"has_roadmap": has_sg, "progress_pct": roadmap_pct, "tasks_due": 2 if roadmap_pct < 100 else 0, "next_task": {"id": "t1", "title": "Build Docker API"}, "stalled_days": stalled_days},
        "history": {"items": history_items or [], "last_outcome": None},
    }


now_iso = datetime.now(timezone.utc).isoformat()

SYNTHETIC_STATES = [
    ("1_new_user", _make_obs(onboarding_done=False, has_ats=False, has_iv=False, has_sg=False, crs=None), "complete_profile"),
    ("2_no_resume", _make_obs(has_ats=False, has_iv=False, has_sg=False, crs=None), "fix_resume"),
    ("3_resume_only", _make_obs(has_iv=False, has_sg=False, crs=75), "practice_interview"),
    ("4_no_skillgap", _make_obs(has_sg=False, crs=76), "update_roadmap"),
    ("5_stalled_roadmap", _make_obs(roadmap_pct=20, stalled_days=8.5, ats_val=0.75, aq_val=0.75), "follow_roadmap"),
    ("6_weak_completeness", _make_obs(ats_val=0.84, aq_val=0.45, comp_val=0.80, sg_val=0.82, weakest_dim="completeness", roadmap_pct=90), "practice_interview"),
    ("7_low_ats", _make_obs(ats_val=0.42, aq_val=0.82, comp_val=0.85, sg_val=0.80, roadmap_pct=90), "fix_resume"),
    ("8_low_composure", _make_obs(ats_val=0.84, aq_val=0.82, comp_val=0.40, sg_val=0.82, roadmap_pct=90), "practice_interview"),
    ("9_all_strong_no_jobs", _make_obs(ats_val=0.86, aq_val=0.84, comp_val=0.88, sg_val=0.85, acad_val=0.88, crs=86, has_jobs=False, roadmap_pct=100), "explore_jobs"),
    ("10_all_strong_with_jobs", _make_obs(ats_val=0.86, aq_val=0.84, comp_val=0.88, sg_val=0.85, acad_val=0.88, crs=86, has_jobs=True, roadmap_pct=100), "maintain"),
    (
        "11_dismissed_fix_resume",
        _make_obs(
            ats_val=0.42,
            aq_val=0.60,
            comp_val=0.75,
            sg_val=0.80,
            roadmap_pct=90,
            history_items=[{"type": "fix_resume", "status": "dismissed", "created_at": now_iso, "features_before": {"ats_score": 0.42}}],
        ),
        "practice_interview",
    ),
    ("12_stale_ats", _make_obs(ats_val=0.68, ats_stale=True, aq_val=0.82, comp_val=0.85, sg_val=0.82, roadmap_pct=90), "fix_resume"),
]


@pytest.mark.parametrize("name,obs,expected_type", SYNTHETIC_STATES)
def test_policy_12_synthetic_states(name, obs, expected_type):
    candidates = policy.decide_candidates(obs)
    assert len(candidates) >= 1, f"{name}: no candidates"
    assert candidates[0]["type"] == expected_type, f"{name}: got {candidates[0]['type']}"
    if name == "6_weak_completeness":
        assert candidates[0]["payload"]["focus_dimension"] == "completeness"
    if name == "8_low_composure":
        assert candidates[0]["payload"]["focus_dimension"] == "composure"
    if name == "12_stale_ats":
        assert "ATS_STALE" in candidates[0]["reason_codes"]


def test_llm_guardrails_reject_invalid_malformed_and_promises(monkeypatch, fake_db):
    uid = "u-guard"
    now = datetime.now(timezone.utc).isoformat()
    fake_db["users"].insert_one(
        {
            "id": uid,
            "latest_scores": {
                "ats": {"score": 45, "at": now},
                "interview": {"answer_quality": 80, "dimension_means": {"correctness": 8, "completeness": 8, "relevance": 8, "clarity": 8}, "composure": 85, "at": now},
                "skillgap": {"gap_ratio": 0.2, "at": now},
            },
        }
    )
    fake_db["profiles"].insert_one({"user_id": uid, "cgpa": 8.5, "target_role_title": "Full Stack Developer", "onboarding_done": True})

    # 1. Invalid action type -> falls back to rule
    monkeypatch.setattr(
        llm_client,
        "generate_json",
        lambda **_kw: (
            mentor_service.MentorLLMOutput(chosen_action_type="hack_database", rationale="Bad action", message="Try hacking."),
            {"provider": "gemini"},
        ),
    )
    r1 = mentor_service.get_next_recommendation(uid, fake_db, force_refresh=True)
    assert r1["mode"] == "rule"
    assert r1["action"]["type"] == "fix_resume"

    # 2. Timeout / malformed JSON (returns None) -> rule
    monkeypatch.setattr(llm_client, "generate_json", lambda **_kw: (None, {"error": "timeout"}))
    r2 = mentor_service.get_next_recommendation(uid, fake_db, force_refresh=True)
    assert r2["mode"] == "rule"

    # 3. Promise/guarantee phrasing -> rejected, rule
    monkeypatch.setattr(
        llm_client,
        "generate_json",
        lambda **_kw: (
            mentor_service.MentorLLMOutput(chosen_action_type="fix_resume", rationale="Good", message="This will guarantee your placement!"),
            {"provider": "gemini"},
        ),
    )
    r3 = mentor_service.get_next_recommendation(uid, fake_db, force_refresh=True)
    assert r3["mode"] == "rule"

    # 4. Valid LLM choice -> mode == "llm"
    monkeypatch.setattr(
        llm_client,
        "generate_json",
        lambda **_kw: (
            mentor_service.MentorLLMOutput(chosen_action_type="fix_resume", rationale="Low ATS is quick to improve.", message="Update your resume bullets with metrics."),
            {"provider": "gemini"},
        ),
    )
    r4 = mentor_service.get_next_recommendation(uid, fake_db, force_refresh=True)
    assert r4["mode"] == "llm"
    assert r4["action"]["type"] == "fix_resume"


def test_closed_loop_event_and_cache_invalidation(monkeypatch, client, fake_db):
    uid, headers = _register(client, "loop@example.com")
    now = datetime.now(timezone.utc).isoformat()
    fake_db["users"].update_one(
        {"id": uid},
        {
            "$set": {
                "latest_scores": {
                    "ats": {"score": 45, "at": now},
                    "interview": {"answer_quality": 80, "dimension_means": {"correctness": 8, "completeness": 8, "relevance": 8, "clarity": 8}, "composure": 85, "at": now},
                    "skillgap": {"gap_ratio": 0.2, "at": now},
                }
            }
        },
    )
    fake_db["profiles"].insert_one({"user_id": uid, "cgpa": 8.5, "target_role_title": "Full Stack Developer", "onboarding_done": True})

    calls = {"n": 0}

    def fake_llm(**_kw):
        calls["n"] += 1
        return (
            mentor_service.MentorLLMOutput(chosen_action_type="fix_resume", rationale="ATS is 45.", message="Improve your resume ATS score."),
            {"provider": "gemini"},
        )

    monkeypatch.setattr(llm_client, "generate_json", fake_llm)

    # First call hits LLM, second call uses cache
    res1 = client.post("/api/mentor/next", headers=headers, json={})
    res2 = client.post("/api/mentor/next", headers=headers, json={})
    assert res1.status_code == 200
    assert res2.status_code == 200
    assert calls["n"] == 1

    action_id = res1.get_json()["action_id"]
    assert res1.get_json()["action"]["type"] == "fix_resume"

    # Simulate resume ATS improvement -> on_event("ats")
    fake_db["users"].update_one(
        {"id": uid},
        {
            "$set": {
                "latest_scores": {
                    "ats": {"score": 85, "at": datetime.now(timezone.utc).isoformat()},
                    "interview": {"answer_quality": 80, "dimension_means": {"correctness": 8, "completeness": 8, "relevance": 8, "clarity": 8}, "composure": 85, "at": now},
                    "skillgap": {"gap_ratio": 0.2, "at": now},
                }
            }
        },
    )
    updated = mentor_service.on_event(uid, "ats", fake_db)
    assert updated == 1

    log_res = client.get("/api/mentor/log", headers=headers)
    assert log_res.status_code == 200
    items = log_res.get_json()["items"]
    assert items[0]["action_id"] == action_id
    assert items[0]["status"] == "done"
    assert items[0]["outcome"]["crs_delta"] > 0

    # Cache invalidated -> next call triggers LLM again
    res3 = client.post("/api/mentor/next", headers=headers, json={})
    assert res3.status_code == 200
    assert calls["n"] == 2


def test_feedback_weekly_plan_settings_and_rate_limit(client, fake_db):
    uid, headers = _register(client, "fb@example.com")
    _, other_headers = _register(client, "other@example.com")

    # Weekly plan & settings
    wp = client.get("/api/mentor/weekly-plan", headers=headers)
    assert wp.status_code == 200
    assert len(wp.get_json()["items"]) >= 1

    s_res = client.put("/api/mentor/settings", headers=headers, json={"use_llm": False, "snooze_hours": 12})
    assert s_res.status_code == 200
    assert s_res.get_json()["use_llm"] is False

    nxt = client.post("/api/mentor/next", headers=headers, json={})
    assert nxt.status_code == 200
    assert nxt.get_json()["mode"] == "rule"
    aid = nxt.get_json()["action_id"]

    # Other user cannot submit feedback on uid's action
    assert client.post("/api/mentor/feedback", headers=other_headers, json={"action_id": aid, "status": "dismissed"}).status_code == 404
    assert client.post("/api/mentor/feedback", headers=headers, json={"action_id": aid, "status": "snoozed"}).status_code == 200

    # Rate limit check
    for _ in range(mentor_config.RATE_LIMIT_PER_MIN - 1):
        assert client.post("/api/mentor/next", headers=headers, json={}).status_code == 200
    assert client.post("/api/mentor/next", headers=headers, json={}).status_code == 429

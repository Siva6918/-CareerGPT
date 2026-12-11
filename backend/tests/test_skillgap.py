"""Module 3 (Skill Gap & Roadmap) pytest suite."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app import create_app
from modules.resume.tracks import get_track_requirements
from modules.skillgap.catalog_loader import get_catalog
from tests.test_smoke import FakeDB


@pytest.fixture()
def ctx():
    fake_db = FakeDB()
    app = create_app({
        "TESTING": True,
        "TEST_DB": fake_db,
        "JWT_SECRET_KEY": "test-secret-for-skillgap-suite-32b!",
    })
    with app.test_client() as test_client:
        yield test_client, fake_db


def _auth_headers(client, email: str) -> dict[str, str]:
    res = client.post(
        "/api/auth/register",
        json={"name": "Skill Gap Student", "email": email, "password": "Password123"},
    )
    token = res.get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_gap_bounds_self_rating_prerequisites_hours_and_catalog(ctx):
    client, fake_db = ctx
    ha = _auth_headers(client, "sgusera@example.edu")
    hb = _auth_headers(client, "sguserb@example.edu")

    # 1. Zero skills -> gap_ratio == 1.0
    r_none = client.post(
        "/api/skillgap/analyze",
        headers=ha,
        json={"target": "track:full-stack", "weeks": 4, "hours_per_week": 10},
    )
    assert r_none.status_code == 200
    d_none = r_none.get_json()
    assert d_none["gap_ratio"] == 1.0
    assert d_none["mode"] in {"template", "llm"}

    # 2. All CORE (top 10) required skills present -> gap_ratio == 0.0
    fs_skills = [s["display_name"] for s in get_track_requirements()["full-stack"]["skills"][:10]]
    all_ratings = {sk: 3 for sk in fs_skills}
    r_all = client.post(
        "/api/skillgap/analyze",
        headers=ha,
        json={"target": "track:full-stack", "weeks": 4, "hours_per_week": 10, "self_ratings": all_ratings, "ecosystem": "any"},
    )
    assert r_all.status_code == 200
    assert r_all.get_json()["gap_ratio"] == 0.0
    assert "0 hours" in r_all.get_json()["roadmap"]["leftover_note"].lower()

    # 3. Adding a missing skill or self-rating 1 (partial credit 0.4) lowers gap_ratio
    top_req = fs_skills[0]
    r_partial = client.post(
        "/api/skillgap/analyze",
        headers=ha,
        json={"target": "track:full-stack", "weeks": 4, "hours_per_week": 10, "self_ratings": {top_req: 1}},
    )
    assert r_partial.status_code == 200
    assert r_partial.get_json()["gap_ratio"] < 1.0

    # 4. Prerequisites before dependents & hour caps & valid catalog resource_ids
    r_plan = client.post(
        "/api/skillgap/analyze",
        headers=ha,
        json={
            "target": "track:full-stack",
            "weeks": 4,
            "hours_per_week": 12,
            "self_ratings": {"HTML": 2, "CSS": 2, "JavaScript": 2},
        },
    )
    assert r_plan.status_code == 200
    plan = r_plan.get_json()
    assert plan["ecosystem"] == "js/ts"
    assert all(m["display_name"] != "Java" for m in plan["missing_skills"])
    assert "your core gap is about" in plan["roadmap"]["leftover_note"].lower()
    rm = plan["roadmap"]
    catalog_ids = set(get_catalog()["by_id"].keys())

    total_hours = 0
    seen_task_skills = []
    for wk in rm["weeks"]:
        assert wk["hours"] <= 12
        total_hours += wk["hours"]
        for t in wk["tasks"]:
            if t["type"] == "learn":
                seen_task_skills.append(t["skill"])
            for rid in t.get("resource_ids", []):
                assert rid in catalog_ids or rid.startswith("search_")
    assert total_hours <= 4 * 12

    # If both Docker and Kubernetes appear, Docker must appear no later than Kubernetes
    if "Docker" in seen_task_skills and "Kubernetes" in seen_task_skills:
        assert seen_task_skills.index("Docker") <= seen_task_skills.index("Kubernetes")

    # 5. Task progress toggle & ownership isolation
    rm_id = plan["roadmap_id"]
    first_task_id = rm["weeks"][0]["tasks"][0]["id"]
    assert client.patch(f"/api/skillgap/roadmap/{rm_id}/tasks/{first_task_id}", headers=hb, json={"done": True}).status_code == 404
    t_res = client.patch(f"/api/skillgap/roadmap/{rm_id}/tasks/{first_task_id}", headers=ha, json={"done": True})
    assert t_res.status_code == 200
    assert t_res.get_json()["progress_pct"] > 0

    # 6. Mark skill learned adds once without duplicates and lowers gap_ratio
    prev_gap = plan["gap_ratio"]
    l1 = client.post("/api/skillgap/skills/learned", headers=ha, json={"skill": "React"})
    l2 = client.post("/api/skillgap/skills/learned", headers=ha, json={"skill": "React"})
    assert l1.status_code == 200 and l2.status_code == 200
    assert l1.get_json()["added"] is True
    assert l2.get_json()["added"] is False
    assert l1.get_json()["analysis"]["gap_ratio"] < prev_gap

    # 7. Regenerate + latest
    assert client.post(f"/api/skillgap/roadmap/{rm_id}/regenerate", headers=ha, json={"weeks": 6, "hours_per_week": 15}).status_code == 200
    assert client.get("/api/skillgap/latest", headers=ha).status_code == 200


def test_sanity_print_4week_plans(ctx):
    client, _ = ctx
    h1 = _auth_headers(client, "sanity_fs@example.edu")
    r_fs = client.post(
        "/api/skillgap/analyze",
        headers=h1,
        json={
            "target": "track:full-stack",
            "weeks": 4,
            "hours_per_week": 10,
            "self_ratings": {"HTML": 2, "CSS": 2, "JavaScript": 2},
        },
    ).get_json()
    print("\n=== SANITY PLAN (A): HTML/CSS/JS -> Full Stack Developer (4w x 10h) ===")
    print(f"gap_ratio={r_fs['gap_ratio']}, coverage_pct={r_fs['coverage_pct']}%")
    for wk in r_fs["roadmap"]["weeks"]:
        print(f"Week {wk['week']} ({wk['hours']}h): {wk['focus']} | tasks={[t['title'] for t in wk['tasks']]}")
    if r_fs["roadmap"]["leftover_note"]:
        print("Leftover:", r_fs["roadmap"]["leftover_note"])

    h2 = _auth_headers(client, "sanity_da@example.edu")
    r_da = client.post(
        "/api/skillgap/analyze",
        headers=h2,
        json={
            "target": "track:data-analyst",
            "weeks": 4,
            "hours_per_week": 10,
            "self_ratings": {"Python": 1},
        },
    ).get_json()
    print("\n=== SANITY PLAN (B): Python basics -> Data Analyst (4w x 10h) ===")
    print(f"gap_ratio={r_da['gap_ratio']}, coverage_pct={r_da['coverage_pct']}%")
    for wk in r_da["roadmap"]["weeks"]:
        print(f"Week {wk['week']} ({wk['hours']}h): {wk['focus']} | tasks={[t['title'] for t in wk['tasks']]}")
    if r_da["roadmap"]["leftover_note"]:
        print("Leftover:", r_da["roadmap"]["leftover_note"])


def test_mern_good_vs_weak_gap_ratio(ctx):
    import io
    from tests.test_resume import _make_pdf_bytes

    client, _ = ctx
    h = _auth_headers(client, "merngap@example.edu")
    good_pdf = _make_pdf_bytes([
        "Rohan Verma | rohan@example.edu",
        "Skills",
        "JavaScript, React, Node.js, HTML, CSS, TypeScript, SQL, Git, Docker, REST API",
        "Projects",
        "- Built full-stack MERN e-commerce platform with JWT auth and REST APIs.",
    ])
    weak_pdf = _make_pdf_bytes([
        "Arjun Kumar | Student Resume",
        "Worked on college mini project using computers and websites.",
        "Helped with team coordination, presentation slides, and general documentation for semester work.",
    ])

    rg = client.post(
        "/api/resume/analyze",
        headers=h,
        data={"target_role_soc": "track:full-stack", "file": (io.BytesIO(good_pdf), "good_mern.pdf")},
        content_type="multipart/form-data",
    )
    rw = client.post(
        "/api/resume/analyze",
        headers=h,
        data={"target_role_soc": "track:full-stack", "file": (io.BytesIO(weak_pdf), "weak_mern.pdf")},
        content_type="multipart/form-data",
    )
    assert rg.status_code == 200 and rw.status_code == 200

    r_g_gap = client.post(
        "/api/skillgap/analyze",
        headers=h,
        json={"resume_id": rg.get_json()["resume_id"], "target": "track:full-stack"},
    )
    assert r_g_gap.status_code == 200, r_g_gap.get_json()
    gap_good = r_g_gap.get_json()["gap_ratio"]

    r_w_gap = client.post(
        "/api/skillgap/analyze",
        headers=h,
        json={"resume_id": rw.get_json()["resume_id"], "target": "track:full-stack"},
    )
    assert r_w_gap.status_code == 200, r_w_gap.get_json()
    gap_weak = r_w_gap.get_json()["gap_ratio"]
    print(f"MERN gap_ratio -> good={gap_good:.4f}, weak={gap_weak:.4f}")
    assert gap_good < gap_weak and gap_good <= 0.25


def test_skillgap_optional_llm_wording_mocked(ctx):
    from unittest.mock import patch
    from modules.skillgap.service import RoadmapWordingSchema, WeekWordingSchema

    client, _ = ctx
    h = _auth_headers(client, "sgllm@example.edu")
    catalog_ids = set(get_catalog()["by_id"].keys())

    mock_resp = RoadmapWordingSchema(
        weeks=[
            WeekWordingSchema(
                week_focus_sentence=f"LLM Week {i}: master core skills cleanly.",
                project_idea_text=f"LLM Project {i}: build and test a small module.",
            )
            for i in range(1, 5)
        ]
    )
    with patch("modules.skillgap.service.generate_json", return_value=(mock_resp, {"provider": "gemini"})):
        r = client.post(
            "/api/skillgap/analyze",
            headers=h,
            json={"target": "track:full-stack", "weeks": 4, "hours_per_week": 10},
        )
    assert r.status_code == 200
    data = r.get_json()
    assert data["mode"] == "llm"
    assert data["roadmap"]["weeks"][0]["focus"].startswith("LLM Week 1:")
    for wk in data["roadmap"]["weeks"]:
        for t in wk["tasks"]:
            for rid in t.get("resource_ids", []):
                assert rid in catalog_ids or rid.startswith("search_")

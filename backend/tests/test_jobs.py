"""Module 4 (Job Recommender) pytest suite."""

from __future__ import annotations

import io
import sys
import time
from collections import Counter
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app import create_app
from tests.test_resume import _make_pdf_bytes
from tests.test_smoke import FakeDB


@pytest.fixture()
def client():
    fake_db = FakeDB()
    app = create_app({
        "TESTING": True,
        "TEST_DB": fake_db,
        "JWT_SECRET_KEY": "test-secret-for-jobs-suite-32bytes!",
    })
    with app.test_client() as test_client:
        yield test_client


def _auth_headers(client, email: str) -> dict[str, str]:
    res = client.post(
        "/api/auth/register",
        json={"name": "Test Student", "email": email, "password": "Password123"},
    )
    token = res.get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_no_profile_data_and_resume_ownership(client):
    ha = _auth_headers(client, "jobusera@example.edu")
    hb = _auth_headers(client, "jobuserb@example.edu")

    r_empty = client.post("/api/jobs/recommend", headers=ha, json={"k": 5})
    assert r_empty.status_code == 400
    assert r_empty.get_json()["error"]["code"] == "NO_PROFILE_DATA"

    # Upload resume for User A
    pdf = _make_pdf_bytes([
        "Ananya Rao | ananya@example.edu",
        "Skills",
        "MongoDB, Express.js, React, Node.js, JavaScript, TypeScript, Docker, Git",
        "Projects",
        "- Built full-stack MERN portal with REST APIs and JWT auth.",
    ])
    up = client.post(
        "/api/resume/analyze",
        headers=ha,
        data={"target_role_soc": "track:full-stack", "file": (io.BytesIO(pdf), "ananya.pdf")},
        content_type="multipart/form-data",
    )
    assert up.status_code == 200
    rid = up.get_json()["resume_id"]

    # User B cannot use User A's resume_id
    r_steal = client.post("/api/jobs/recommend", headers=hb, json={"resume_id": rid, "k": 5})
    assert r_steal.status_code == 404
    assert r_steal.get_json()["error"]["code"] == "RESUME_NOT_FOUND"


def test_recommend_sorting_cap_filters_and_latency(client):
    h = _auth_headers(client, "jobsort@example.edu")

    # Warm up once
    r_warm = client.post(
        "/api/jobs/recommend",
        headers=h,
        json={"track": "track:full-stack", "skills": ["React", "Node.js", "MongoDB", "JavaScript", "Docker"], "k": 10},
    )
    assert r_warm.status_code == 200

    # Measure warm search latency (< 200ms target)
    t0 = time.perf_counter()
    r = client.post(
        "/api/jobs/recommend",
        headers=h,
        json={"track": "track:full-stack", "skills": ["React", "Node.js", "MongoDB", "JavaScript", "Docker"], "k": 10},
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    print(f"Warm /api/jobs/recommend latency: {elapsed_ms:.2f} ms")
    assert elapsed_ms < 200.0
    assert r.status_code == 200
    data = r.get_json()
    assert "mock" not in data
    jobs = data["jobs"]
    assert len(jobs) == 10

    # Sorted by match_pct descending
    scores = [j["match_pct"] for j in jobs]
    assert scores == sorted(scores, reverse=True)

    # Max 2 jobs per company in top 10
    comp_counts = Counter(j["company"].strip().lower() for j in jobs[:10])
    assert all(c <= 2 for c in comp_counts.values())

    # Filters really filter
    r_wt = client.post(
        "/api/jobs/recommend",
        headers=h,
        json={
            "track": "track:sde",
            "skills": ["Python", "Java", "SQL", "Git"],
            "k": 10,
            "filters": {"work_type": "Full-time"},
        },
    )
    assert r_wt.status_code == 200
    for j in r_wt.get_json()["jobs"]:
        assert (j["work_type"] or "").lower() == "full-time"

    r_rem = client.post(
        "/api/jobs/recommend",
        headers=h,
        json={
            "track": "track:sde",
            "skills": ["Python", "Java", "SQL", "Git"],
            "k": 10,
            "filters": {"remote": True},
        },
    )
    assert r_rem.status_code == 200
    for j in r_rem.get_json()["jobs"]:
        assert "remote" in (j["location"] or "").lower() or "remote" in (j["title"] or "").lower()


def test_mern_vs_data_science_titles_and_saved_jobs(client):
    ha = _auth_headers(client, "mernjobs@example.edu")
    hb = _auth_headers(client, "dsjobs@example.edu")

    r_mern = client.post(
        "/api/jobs/recommend",
        headers=ha,
        json={
            "track": "track:full-stack",
            "skills": ["MongoDB", "Express.js", "React", "Node.js", "JavaScript", "HTML", "CSS", "REST API"],
            "k": 5,
        },
    )
    assert r_mern.status_code == 200
    mern_titles = [j["title"] for j in r_mern.get_json()["jobs"]]
    print("MERN top 5 titles:", mern_titles)
    assert any(
        any(kw in t.lower() for kw in ("full", "web", "react", "node", "front", "software", "developer", "javascript"))
        for t in mern_titles
    )

    r_ds = client.post(
        "/api/jobs/recommend",
        headers=hb,
        json={
            "track": "track:ml-ds",
            "skills": ["Python", "Machine Learning", "PyTorch", "TensorFlow", "SQL", "Pandas", "Scikit-Learn"],
            "k": 5,
        },
    )
    assert r_ds.status_code == 200
    ds_titles = [j["title"] for j in r_ds.get_json()["jobs"]]
    print("Data Science top 5 titles:", ds_titles)
    assert any(
        any(kw in t.lower() for kw in ("data", "machine learning", "ml", "ai", "scientist", "analyst"))
        for t in ds_titles
    )

    # Facets + detail + per-user save/list/unsave
    f_res = client.get("/api/jobs/facets", headers=ha)
    assert f_res.status_code == 200
    assert "experience_levels" in f_res.get_json()

    jid = r_mern.get_json()["jobs"][0]["job_id"]
    assert client.post("/api/jobs/saved", headers=ha, json={"job_id": jid}).status_code == 200
    assert len(client.get("/api/jobs/saved", headers=ha).get_json()["jobs"]) == 1
    assert len(client.get("/api/jobs/saved", headers=hb).get_json()["jobs"]) == 0
    assert client.get(f"/api/jobs/{jid}", headers=ha).get_json()["is_saved"] is True
    assert client.delete(f"/api/jobs/saved/{jid}", headers=ha).status_code == 200
    assert len(client.get("/api/jobs/saved", headers=ha).get_json()["jobs"]) == 0

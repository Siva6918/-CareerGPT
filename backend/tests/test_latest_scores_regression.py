"""Regression tests verifying users.latest_scores.<module> and CRS recompute on each module."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from tests.test_smoke import FakeDB


@pytest.fixture
def fake_db():
    return FakeDB()


@pytest.fixture
def client(fake_db):
    app = create_app({"TESTING": True, "JWT_SECRET_KEY": "test-reg-secret-key-min-32-bytes!!", "TEST_DB": fake_db})
    return app.test_client()


def test_all_four_modules_write_latest_scores_and_recompute_crs(client, fake_db, monkeypatch):
    reg = client.post("/api/auth/register", json={"name": "Reg User", "email": "reg@example.edu", "password": "Password123!"})
    assert reg.status_code == 201
    uid = reg.get_json()["user"]["id"]
    headers = {"Authorization": f"Bearer {reg.get_json()['token']}"}

    # Profile with academics (1st CRS feature)
    p = client.put(
        "/api/profile",
        headers=headers,
        json={
            "cgpa": 8.5,
            "branch": "CSE",
            "backlogs": 0,
            "internships": 1,
            "target_role_soc": "15-1252.00",
            "target_role_title": "Software Developers",
            "consent_camera_mic": True,
        },
    )
    assert p.status_code == 200

    # 1. Resume ATS -> latest_scores.ats + CRS unlocked (2nd feature)
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 750, "Skills: Python, React, TypeScript, Node.js, PostgreSQL, Docker, Git")
    c.drawString(72, 730, "Projects: Built a full stack web application with REST APIs and reduced latency by 35%")
    c.drawString(72, 710, "Education: B.Tech Computer Science CGPA 8.5")
    c.save()
    buf.seek(0)

    r_res = client.post(
        "/api/resume/analyze",
        headers=headers,
        data={"file": (buf, "resume.pdf"), "track": "full-stack"},
        content_type="multipart/form-data",
    )
    assert r_res.status_code == 200

    user_doc = fake_db["users"].find_one({"id": uid})
    assert user_doc["latest_scores"]["ats"]["score"] is not None
    assert user_doc["latest_scores"]["crs"]["crs"] is not None

    # 2. Jobs -> latest_scores.jobs
    r_jobs = client.post("/api/jobs/recommend", headers=headers, json={"k": 5})
    assert r_jobs.status_code == 200
    user_doc = fake_db["users"].find_one({"id": uid})
    assert user_doc["latest_scores"]["jobs"]["top1_match"] is not None

    # 3. Skill Gap -> latest_scores.skillgap & roadmap_progress + CRS updated
    r_sg = client.post("/api/skillgap/analyze", headers=headers, json={"track": "full-stack", "weeks": 4})
    assert r_sg.status_code == 200
    user_doc = fake_db["users"].find_one({"id": uid})
    assert user_doc["latest_scores"]["skillgap"]["gap_ratio"] is not None
    assert user_doc["latest_scores"]["roadmap_progress"]["pct"] == 0
    assert user_doc["latest_scores"]["crs"]["crs"] is not None

    # 4. Mock Interview -> latest_scores.interview + CRS updated
    import llm_client

    monkeypatch.setattr(llm_client, "generate_json", lambda **_kw: (None, {"error": "mock_offline"}))
    s_res = client.post("/api/interview/start", headers=headers, json={"track": "full-stack", "type": "mixed", "num_questions": 3})
    assert s_res.status_code == 200
    s_data = s_res.get_json()
    sid = s_data["session_id"]
    qid = s_data["question"]["id"]

    a_res = client.post(
        "/api/interview/answer",
        headers=headers,
        json={"session_id": sid, "question_id": qid, "transcript": "REST APIs use stateless HTTP verbs and proper status codes."},
    )
    assert a_res.status_code == 200

    f_res = client.post("/api/interview/finish", headers=headers, json={"session_id": sid})
    assert f_res.status_code == 200
    user_doc = fake_db["users"].find_one({"id": uid})
    assert user_doc["latest_scores"]["interview"]["answer_quality"] is not None
    assert user_doc["latest_scores"]["crs"]["crs"] is not None

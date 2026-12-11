"""Security, auth-matrix, DELETE /api/me, and log-hygiene tests."""

from __future__ import annotations

import io
import logging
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
    app = create_app({"TESTING": True, "JWT_SECRET_KEY": "test-sec-key-at-least-32-bytes-ok!", "TEST_DB": fake_db})
    return app.test_client()


def _register(client, email: str):
    r = client.post("/api/auth/register", json={"name": "Sec User", "email": email, "password": "Password123!"})
    assert r.status_code == 201
    d = r.get_json()
    return d["user"]["id"], {"Authorization": f"Bearer {d['token']}"}


def test_auth_matrix_unauthenticated_and_cross_user_isolation(client, fake_db, monkeypatch):
    # 1. All non-public endpoints must return 401 without JWT
    protected_calls = [
        ("GET", "/api/auth/me"),
        ("PUT", "/api/profile"),
        ("GET", "/api/profile/full"),
        ("DELETE", "/api/me"),
        ("GET", "/api/roles?q=software"),
        ("POST", "/api/resume/analyze"),
        ("GET", "/api/resume/history"),
        ("POST", "/api/jobs/recommend"),
        ("GET", "/api/jobs/saved"),
        ("POST", "/api/skillgap/analyze"),
        ("GET", "/api/skillgap/latest"),
        ("POST", "/api/interview/start"),
        ("GET", "/api/interview/sessions"),
        ("GET", "/api/crs"),
        ("POST", "/api/crs/recompute"),
        ("GET", "/api/crs/history"),
        ("GET", "/api/crs/methodology"),
        ("PUT", "/api/crs/pilot-consent"),
        ("DELETE", "/api/crs/pilot-data"),
        ("POST", "/api/mentor/next"),
        ("POST", "/api/mentor/feedback"),
        ("GET", "/api/mentor/log"),
        ("GET", "/api/mentor/weekly-plan"),
        ("PUT", "/api/mentor/settings"),
    ]
    for method, path in protected_calls:
        res = client.open(path, method=method, json={})
        assert res.status_code == 401, f"{method} {path} returned {res.status_code}, expected 401"

    # 2. Cross-user isolation: User B cannot access/modify User A's resources
    uid_a, ha = _register(client, "usera_sec@example.edu")
    uid_b, hb = _register(client, "userb_sec@example.edu")

    client.put(
        "/api/profile",
        headers=ha,
        json={"cgpa": 8.4, "branch": "CSE", "backlogs": 0, "internships": 1, "target_role_soc": "15-1252.00", "target_role_title": "Software Developers", "consent_camera_mic": True},
    )

    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 750, "SECRET_RESUME_MARKER_XYZ Full Stack Developer Resume")
    c.drawString(72, 730, "Skills: Python, React, TypeScript, Node.js, PostgreSQL, Docker, Git, AWS")
    c.drawString(72, 710, "Projects: Built a full stack web application with REST APIs reducing latency by 35%")
    c.drawString(72, 690, "Education: B.Tech Computer Science CGPA 8.4 RGMCET")
    c.save()
    buf.seek(0)

    r_res = client.post("/api/resume/analyze", headers=ha, data={"file": (buf, "a.pdf"), "track": "full-stack"}, content_type="multipart/form-data")
    assert r_res.status_code == 200
    resume_id = r_res.get_json()["resume_id"]

    # User B cannot view, download, or delete User A's resume
    assert client.get(f"/api/resume/{resume_id}/download", headers=hb).status_code in {403, 404}
    assert client.delete(f"/api/resume/{resume_id}", headers=hb).status_code in {403, 404}

    # User B cannot use User A's resume_id in jobs or skillgap
    assert client.post("/api/jobs/recommend", headers=hb, json={"resume_id": resume_id}).status_code in {400, 403, 404}
    assert client.post("/api/skillgap/analyze", headers=hb, json={"resume_id": resume_id, "track": "full-stack"}).status_code in {403, 404}

    # User B cannot access User A's roadmap
    sg_a = client.post("/api/skillgap/analyze", headers=ha, json={"track": "full-stack", "weeks": 4}).get_json()
    rm_id = sg_a["roadmap_id"]
    t_id = sg_a["roadmap"]["weeks"][0]["tasks"][0]["id"]
    assert client.patch(f"/api/skillgap/roadmap/{rm_id}/tasks/{t_id}", headers=hb, json={"done": True}).status_code in {403, 404}

    # User B cannot access User A's interview session/report or delete it
    import llm_client

    monkeypatch.setattr(llm_client, "generate_json", lambda **_kw: (None, {"error": "off"}))
    s_a = client.post("/api/interview/start", headers=ha, json={"track": "full-stack", "type": "mixed", "num_questions": 3}).get_json()
    sid = s_a["session_id"]
    assert client.post("/api/interview/answer", headers=hb, json={"session_id": sid, "question_id": s_a["question"]["id"], "transcript": "SECRET_TRANSCRIPT_MARKER_XYZ"}).status_code in {403, 404}
    assert client.get(f"/api/interview/report/{sid}", headers=hb).status_code in {403, 404}
    assert client.delete(f"/api/interview/session/{sid}", headers=hb).status_code in {403, 404}

    # User B cannot submit feedback on User A's mentor action
    m_a = client.post("/api/mentor/next", headers=ha, json={}).get_json()
    assert client.post("/api/mentor/feedback", headers=hb, json={"action_id": m_a["action_id"], "status": "dismissed"}).status_code in {403, 404}


def test_delete_me_wipes_all_user_data_and_logs_contain_no_secrets(client, fake_db, caplog, monkeypatch):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setenv("GEMINI_API_KEY", "AQ.FakeSecretKeyForLogLeakTest12345")

    uid, headers = _register(client, "wipe@example.edu")
    client.put(
        "/api/profile",
        headers=headers,
        json={"cgpa": 8.0, "branch": "CSE", "backlogs": 0, "internships": 0, "target_role_soc": "15-1252.00", "target_role_title": "Software Developers", "consent_camera_mic": True},
    )
    client.post("/api/mentor/next", headers=headers, json={})
    client.post("/api/crs/recompute", headers=headers)

    del_res = client.delete("/api/me", headers=headers)
    assert del_res.status_code == 200
    assert del_res.get_json()["deleted"] is True

    assert fake_db["users"].find_one({"id": uid}) is None
    assert fake_db["profiles"].find_one({"user_id": uid}) is None
    assert fake_db["mentor_log"].count_documents({"user_id": uid}) == 0
    assert fake_db["crs_history"].count_documents({"user_id": uid}) == 0
    assert client.get("/api/auth/me", headers=headers).status_code == 401

    log_text = caplog.text
    assert "AQ.FakeSecretKeyForLogLeakTest12345" not in log_text
    assert "SECRET_RESUME_MARKER_XYZ" not in log_text
    assert "SECRET_TRANSCRIPT_MARKER_XYZ" not in log_text

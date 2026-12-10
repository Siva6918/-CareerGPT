"""Smoke tests for CareerGPT Step 2 Flask skeleton."""

from __future__ import annotations

import io
import re
import sys
from pathlib import Path
from typing import Any

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app import create_app


class FakeCollection:
    def __init__(self) -> None:
        self.docs: list[dict[str, Any]] = []

    def create_index(self, *_args, **_kwargs) -> None:
        return None

    def _matches(self, doc: dict[str, Any], query: dict[str, Any]) -> bool:
        for key, val in query.items():
            if key == "$or":
                if not any(self._matches(doc, sub) for sub in val):
                    return False
                continue
            doc_val = doc.get(key)
            if isinstance(val, dict) and "$regex" in val:
                pattern = val["$regex"]
                flags = re.IGNORECASE if "i" in val.get("$options", "") else 0
                if isinstance(doc_val, list):
                    if not any(re.search(pattern, str(item), flags) for item in doc_val):
                        return False
                elif not re.search(pattern, str(doc_val or ""), flags):
                    return False
            elif doc_val != val:
                return False
        return True

    def find_one(self, query: dict[str, Any], projection: dict[str, int] | None = None):
        for doc in self.docs:
            if self._matches(doc, query):
                return self._project(doc, projection)
        return None

    def find(self, query: dict[str, Any], projection: dict[str, int] | None = None):
        matched = [self._project(d, projection) for d in self.docs if self._matches(d, query)]
        return FakeCursor(matched)

    def insert_one(self, doc: dict[str, Any]) -> None:
        self.docs.append(dict(doc))

    def update_one(self, query: dict[str, Any], update: dict[str, Any], upsert: bool = False) -> None:
        for idx, doc in enumerate(self.docs):
            if self._matches(doc, query):
                self.docs[idx] = {**doc, **update.get("$set", {})}
                return
        if upsert:
            self.docs.append({**query, **update.get("$set", {})})

    @staticmethod
    def _project(doc: dict[str, Any], projection: dict[str, int] | None) -> dict[str, Any]:
        if not projection:
            return dict(doc)
        include_keys = [k for k, v in projection.items() if v == 1]
        exclude_keys = {k for k, v in projection.items() if v == 0}
        if include_keys:
            return {k: doc.get(k) for k in include_keys if k in doc}
        return {k: v for k, v in doc.items() if k not in exclude_keys}


class FakeCursor:
    def __init__(self, items: list[dict[str, Any]]) -> None:
        self._items = items

    def __iter__(self):
        return iter(self._items)

    def limit(self, n: int) -> list[dict[str, Any]]:
        return self._items[:n]


class FakeDB:
    def __init__(self) -> None:
        self._cols: dict[str, FakeCollection] = {}

    def __getitem__(self, name: str) -> FakeCollection:
        return self._cols.setdefault(name, FakeCollection())

    def command(self, _name: str) -> dict[str, int]:
        return {"ok": 1}


@pytest.fixture()
def client():
    fake_db = FakeDB()
    app = create_app(
        {
            "TESTING": True,
            "JWT_SECRET_KEY": "test-jwt-secret-key-for-pytest",
            "TEST_DB": fake_db,
        }
    )
    return app.test_client()


def _register_and_headers(client) -> dict[str, str]:
    res = client.post(
        "/api/auth/register",
        json={
            "name": "Siva Reddy",
            "email": "siva@rgmcet.ac.in",
            "password": "Password123",
            "roll_no": "22091A0501",
        },
    )
    assert res.status_code == 201
    token = res.get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["db"] == "up"


def test_auth_flow_and_profile_validation(client):
    headers = _register_and_headers(client)

    login_res = client.post(
        "/api/auth/login",
        json={"email": "siva@rgmcet.ac.in", "password": "Password123"},
    )
    assert login_res.status_code == 200
    assert "token" in login_res.get_json()

    me_res = client.get("/api/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.get_json()["onboarding_done"] is False

    bad_profile = client.put(
        "/api/profile",
        headers=headers,
        json={
            "cgpa": 11.5,
            "branch": "CSE",
            "backlogs": 0,
            "internships": 1,
            "target_role_soc": "15-1252.00",
            "target_role_title": "Software Developers",
            "consent_camera_mic": True,
        },
    )
    assert bad_profile.status_code == 400
    err = bad_profile.get_json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert "cgpa" in err["fields"]

    good_profile = client.put(
        "/api/profile",
        headers=headers,
        json={
            "cgpa": 8.4,
            "branch": "CSE",
            "backlogs": 0,
            "internships": 1,
            "target_role_soc": "15-1252.00",
            "target_role_title": "Software Developers",
            "consent_camera_mic": True,
        },
    )
    assert good_profile.status_code == 200
    assert good_profile.get_json()["onboarding_done"] is True


def test_module_mock_endpoints(client):
    headers = _register_and_headers(client)

    roles_res = client.get("/api/roles?q=software", headers=headers)
    assert roles_res.status_code == 200
    assert len(roles_res.get_json()) >= 1

    resume_res = client.post(
        "/api/resume/analyze",
        headers=headers,
        data={
            "target_role_soc": "15-1252.00",
            "file": (io.BytesIO(b"%PDF-1.4 fake"), "resume.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert resume_res.status_code == 200
    assert resume_res.get_json()["mock"] is True

    jobs_res = client.post("/api/jobs/recommend", headers=headers, json={"resume_id": "res_mock_001", "k": 3})
    assert jobs_res.status_code == 200
    assert len(jobs_res.get_json()["jobs"]) == 3

    sg_res = client.post(
        "/api/skillgap/analyze",
        headers=headers,
        json={"resume_id": "res_mock_001", "target_role_soc": "15-1252.00", "weeks": 4},
    )
    assert sg_res.status_code == 200
    assert len(sg_res.get_json()["roadmap"]) == 4

    int_start = client.post(
        "/api/interview/start",
        headers=headers,
        json={"target_role_soc": "15-1252.00", "type": "mixed", "num_questions": 2},
    )
    assert int_start.status_code == 200
    assert int_start.get_json()["mock"] is True

    int_ans = client.post(
        "/api/interview/answer",
        headers=headers,
        json={"session_id": "int_mock_001", "question_id": "q1", "transcript": "Use token bucket."},
    )
    assert int_ans.status_code == 200
    assert "rubric" in int_ans.get_json()

    int_fin = client.post("/api/interview/finish", headers=headers, json={"session_id": "int_mock_001"})
    assert int_fin.status_code == 200
    assert int_fin.get_json()["mock"] is True

    crs_res = client.get("/api/crs", headers=headers)
    assert crs_res.status_code == 200
    assert crs_res.get_json()["mock"] is True

    mentor_res = client.post("/api/mentor/next", headers=headers, json={})
    assert mentor_res.status_code == 200
    assert mentor_res.get_json()["mock"] is True


def test_portfolio_seed_and_public_view(client):
    headers = _register_and_headers(client)

    seed_res = client.post("/api/dev/seed-profile", headers=headers)
    assert seed_res.status_code == 200
    seeded = seed_res.get_json()
    assert seeded["portfolio"]["is_sample"] is True
    username = seeded["portfolio"]["username"]

    pub_res = client.get(f"/api/public/{username}")
    assert pub_res.status_code == 200
    assert pub_res.get_json()["username"] == username

    hide_res = client.put(
        "/api/profile/visibility",
        headers=headers,
        json={"username": username, "is_public": False, "public_sections": {"projects": False}},
    )
    assert hide_res.status_code == 200
    assert client.get(f"/api/public/{username}").status_code == 404

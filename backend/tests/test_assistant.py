"""Tests for per-user AssistantChat routes, isolation, secret filtering, and Forget me."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from app import create_app
from tests.test_smoke import FakeDB


@pytest.fixture()
def ctx():
    db = FakeDB()
    app = create_app({"TESTING": True, "TEST_DB": db, "DISABLE_WARMUP": "1", "JWT_SECRET_KEY": "test-sec-key-at-least-32-bytes-ok!"})
    return app, app.test_client(), db


def _reg(client, email: str, name: str):
    r = client.post("/api/auth/register", json={"name": name, "email": email, "password": "Password123!"})
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.get_json()['token']}"}


def test_assistant_user_isolation_no_secrets_and_forget_me(ctx):
    _, client, _ = ctx
    h1 = _reg(client, "alice@example.edu", "Alice")
    h2 = _reg(client, "bob@example.edu", "Bob")

    captured_systems: list[str] = []

    def fake_llm(messages, max_tokens=1200):
        if messages and messages[0]["role"] == "system":
            captured_systems.append(messages[0]["content"])
        return "Focus on Docker and mock interviews."

    with patch("modules.assistant.routes._call_llm_chat", side_effect=fake_llm), \
         patch("modules.assistant.routes._remember_facts_async"):
        r1 = client.post("/api/assistant/chat", headers=h1, json={"message": "How can I improve?"})
        assert r1.status_code == 200
        assert "Docker" in r1.get_json()["reply"]

    # System prompt contains Alice's safe fields, never password hash or JWT
    assert any("Alice" in s for s in captured_systems)
    assert all("Password123!" not in s and "password_hash" not in s for s in captured_systems)

    # Bob cannot see Alice's chat history
    b_hist = client.get("/api/assistant/history", headers=h2).get_json()["messages"]
    assert b_hist == []

    a_hist = client.get("/api/assistant/history", headers=h1).get_json()["messages"]
    assert len(a_hist) == 2

    # Forget me deletes Alice's history
    del_res = client.delete("/api/assistant/memory", headers=h1)
    assert del_res.status_code == 204
    assert client.get("/api/assistant/history", headers=h1).get_json()["messages"] == []

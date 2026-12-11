"""Fallback chain, repair retry, and temperature-0 cache tests for llm_client."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pydantic import BaseModel

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import llm_client


class TinyOut(BaseModel):
    status: str
    score: int


@pytest.fixture(autouse=True)
def reset_client_state(monkeypatch):
    llm_client.clear_cache()
    llm_client._RATE_BUCKETS.clear()
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setenv("GROQ_MODEL", "llama-3.3-70b-versatile")


def test_gemini_fails_groq_fallback(monkeypatch):
    monkeypatch.setattr(llm_client, "_call_gemini", lambda *_a: (_ for _ in ()).throw(RuntimeError("429 resource_exhausted")))
    monkeypatch.setattr(llm_client, "_call_groq", lambda *_a: '{"status": "ok", "score": 9}')

    out, meta = llm_client.generate_json("hello", TinyOut, temperature=0.2, user_id="u1")
    assert out is not None
    assert out.status == "ok"
    assert meta["provider_used"] == "groq"
    assert meta["fallback_used"] is True
    assert "rate_limit_429" in meta["fallback_reason"]


def test_both_fail_returns_none_with_fallback_reason(monkeypatch):
    monkeypatch.setattr(llm_client, "_call_gemini", lambda *_a: (_ for _ in ()).throw(TimeoutError("timed out")))
    monkeypatch.setattr(llm_client, "_call_groq", lambda *_a: (_ for _ in ()).throw(RuntimeError("503 unavailable")))

    out, meta = llm_client.generate_json("hello2", TinyOut, temperature=0.2, user_id="u2")
    assert out is None
    assert meta["provider_used"] is None
    assert meta["error"] == "ALL_PROVIDERS_FAILED"
    assert meta["fallback_reason"] is not None


def test_malformed_json_repair_retry_then_fallback(monkeypatch):
    calls = {"n": 0}

    def bad_then_good(*_a):
        calls["n"] += 1
        return "not json" if calls["n"] == 1 else '{"status": "repaired", "score": 7}'

    monkeypatch.setattr(llm_client, "_call_gemini", bad_then_good)
    out, meta = llm_client.generate_json("repair-ok", TinyOut, temperature=0.2, user_id="u3")
    assert out is not None
    assert out.status == "repaired"
    assert meta["attempts"] == 2

    # Both initial and repair fail + groq fails -> None
    llm_client.clear_cache()
    monkeypatch.setattr(llm_client, "_call_gemini", lambda *_a: "still bad json")
    monkeypatch.setattr(llm_client, "_call_groq", lambda *_a: "also bad json")
    out2, meta2 = llm_client.generate_json("repair-fail", TinyOut, temperature=0.2, user_id="u4")
    assert out2 is None
    assert meta2["error"] == "ALL_PROVIDERS_FAILED"


def test_temp_zero_response_cache(monkeypatch):
    calls = {"n": 0}

    def count_gemini(*_a):
        calls["n"] += 1
        return '{"status": "cached", "score": 10}'

    monkeypatch.setattr(llm_client, "_call_gemini", count_gemini)
    out1, meta1 = llm_client.generate_json("same-prompt", TinyOut, temperature=0.0, user_id="u5")
    out2, meta2 = llm_client.generate_json("same-prompt", TinyOut, temperature=0.0, user_id="u5")
    assert out1.score == 10 and out2.score == 10
    assert calls["n"] == 1
    assert meta1["cached"] is False
    assert meta2["cached"] is True

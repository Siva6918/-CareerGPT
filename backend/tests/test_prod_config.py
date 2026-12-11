"""Tests for production configuration guards, ProxyFix, and health warmup reporting."""

from __future__ import annotations

import pytest

from app import create_app
from app.config import Config, validate_production_env


def test_validate_production_env_rejects_missing_and_never_prints_values(monkeypatch, capsys):
    secret_val = "super-secret-value-never-print"
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://careergpt.duckdns.org")
    monkeypatch.setenv("MONGODB_URI", secret_val)
    monkeypatch.setenv("JWT_SECRET_KEY", "change-me-please")
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.delenv("PILOT_HMAC_SECRET", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "")

    with pytest.raises(RuntimeError) as exc:
        validate_production_env()

    err = str(exc.value)
    assert "JWT_SECRET_KEY" in err
    assert "PILOT_HMAC_SECRET" in err
    assert "GEMINI_API_KEY" in err
    assert secret_val not in err
    captured = capsys.readouterr()
    assert secret_val not in captured.out


def test_config_production_https_flags(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://careergpt.duckdns.org")
    cfg = Config()
    assert cfg.IS_PRODUCTION is True
    assert cfg.SESSION_COOKIE_SECURE is True
    assert cfg.JWT_COOKIE_SECURE is True
    assert cfg.PREFERRED_URL_SCHEME == "https"
    assert cfg.CORS_ORIGIN == "https://careergpt.duckdns.org"


def test_health_includes_warmup_key():
    app = create_app({"TESTING": True, "DISABLE_WARMUP": "1"})
    client = app.test_client()
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "warmup" in data
    assert "db" in data

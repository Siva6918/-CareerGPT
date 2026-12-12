"""Tests for live India jobs merging, 30-day cutoff, deduplication, and saving."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from modules.jobs.live_jobs import merge_live_jobs, search_live_jobs


def test_merge_live_jobs_dedups_and_filters_old_and_invalid_urls():
    now = time.time()
    recent = (datetime.fromtimestamp(now, tz=timezone.utc) - timedelta(days=3)).isoformat()
    old = (datetime.fromtimestamp(now, tz=timezone.utc) - timedelta(days=45)).isoformat()

    list1 = [
        {"title": "React Developer", "company": "Acme India", "location": "Bengaluru, KA", "url": "https://adzuna.in/job/1", "postedAt": recent, "source": "Adzuna"},
        {"title": "Old Job", "company": "Old Co", "location": "Mumbai", "url": "https://adzuna.in/job/old", "postedAt": old, "source": "Adzuna"},
        {"title": "Bad URL", "company": "X", "location": "Delhi", "url": "javascript:alert(1)", "postedAt": recent, "source": "Adzuna"},
    ]
    list2 = [
        {"title": "React Developer", "company": "Acme India", "location": "Bengaluru", "url": "https://example.com/dup", "postedAt": recent, "source": "LinkedIn"},
        {"title": "Python Backend", "company": "Beta Tech", "location": "Hyderabad", "url": "https://example.com/2", "postedAt": recent, "source": "Indeed"},
    ]
    out = merge_live_jobs([list1, list2], now_ts=now)
    titles = [j["title"] for j in out]
    assert titles == ["React Developer", "Python Backend"]
    assert all(j["job_id"].startswith("live_") for j in out)


def test_search_live_jobs_caches_and_uses_providers(monkeypatch):
    monkeypatch.setenv("ADZUNA_APP_ID", "id1")
    monkeypatch.setenv("ADZUNA_APP_KEY", "key1")
    recent = datetime.now(timezone.utc).isoformat()
    with patch("modules.jobs.live_jobs.fetch_adzuna_india", return_value=[
        {"title": "Full Stack Engineer", "company": "FinTech IN", "location": "Pune, India", "url": "https://adzuna.in/j/1", "postedAt": recent, "source": "Adzuna"}
    ]) as mock_az, patch("modules.jobs.live_jobs.fetch_jsearch_india", return_value=None):
        res1 = search_live_jobs("full stack", "Pune", False)
        res2 = search_live_jobs("full stack", "Pune", False)
        assert len(res1) == 1
        assert res1[0]["source"] == "Adzuna"
        assert mock_az.call_count == 1  # second call served from 6-hour cache

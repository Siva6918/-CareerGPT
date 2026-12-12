"""Live India job search (Adzuna + optional JSearch) with 6-hour caching, 30-day filter, and deduplication."""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any

MAX_AGE_DAYS = 30
CACHE_SECONDS = 6 * 3600  # 6 hours to preserve free-plan quota
_CACHE_LOCK = threading.Lock()
_CACHE: dict[str, tuple[float, list[dict[str, Any]]]] = {}

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_RE = re.compile(r"\s+")
_ALNUM_PIPE_RE = re.compile(r"[^a-z0-9|]")


def _strip_html(text: str | None) -> str:
    return _SPACE_RE.sub(" ", _HTML_TAG_RE.sub(" ", str(text or ""))).strip()


def _parse_iso_ts(raw: str | None) -> float | None:
    if not raw:
        return None
    s = str(raw).strip()
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        try:
            return parsedate_to_datetime(s).timestamp()
        except Exception:
            return None


def _get_json(url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "CareerGPT/1.0", **(headers or {})},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=8.0) as resp:
        return json.loads(resp.read().decode("utf-8"))


def has_live_job_keys() -> bool:
    adzuna_ok = bool(os.getenv("ADZUNA_APP_ID", "").strip() and os.getenv("ADZUNA_APP_KEY", "").strip())
    jsearch_ok = bool(os.getenv("JSEARCH_API_KEY", "").strip())
    return adzuna_ok or jsearch_ok


def fetch_adzuna_india(q: str, location: str = "", remote: bool = False) -> list[dict[str, Any]] | None:
    app_id = os.getenv("ADZUNA_APP_ID", "").strip()
    app_key = os.getenv("ADZUNA_APP_KEY", "").strip()
    if not app_id or not app_key:
        return None
    params: dict[str, str] = {
        "app_id": app_id,
        "app_key": app_key,
        "what": f"{q} remote" if remote else q,
        "results_per_page": "30",
        "max_days_old": str(MAX_AGE_DAYS),
        "sort_by": "date",
    }
    if location:
        params["where"] = location
    qs = urllib.parse.urlencode(params)
    data = _get_json(f"https://api.adzuna.com/v1/api/jobs/in/search/1?{qs}")
    out: list[dict[str, Any]] = []
    for j in data.get("results") or []:
        url = str(j.get("redirect_url") or "").strip()
        out.append(
            {
                "title": _strip_html(j.get("title")),
                "company": str((j.get("company") or {}).get("display_name") or "").strip(),
                "location": str((j.get("location") or {}).get("display_name") or "India").strip(),
                "work_type": str(j.get("contract_time") or j.get("contract_type") or "Full-time").replace("_", " ").title(),
                "experience_level": "",
                "description": _strip_html(j.get("description"))[:500],
                "url": url,
                "postedAt": j.get("created") or None,
                "source": "Adzuna",
            }
        )
    return out


def fetch_jsearch_india(q: str, location: str = "", remote: bool = False) -> list[dict[str, Any]] | None:
    api_key = os.getenv("JSEARCH_API_KEY", "").strip()
    if not api_key:
        return None
    params: dict[str, str] = {
        "query": f"{q} in {location or 'India'}",
        "country": "in",
        "date_posted": "month",
    }
    if remote:
        params["work_from_home"] = "true"
    qs = urllib.parse.urlencode(params)
    data = _get_json(f"https://api.openwebninja.com/jsearch/search-v2?{qs}", headers={"x-api-key": api_key})
    raw_data = data.get("data")
    items = raw_data if isinstance(raw_data, list) else (raw_data or {}).get("jobs") or []
    out: list[dict[str, Any]] = []
    for j in items:
        loc = j.get("job_location") or j.get("job_city") or "India"
        out.append(
            {
                "title": str(j.get("job_title") or "").strip(),
                "company": str(j.get("employer_name") or "").strip(),
                "location": str(loc).strip(),
                "work_type": str(j.get("job_employment_type") or "Full-time").replace("_", " ").title(),
                "experience_level": "",
                "description": _strip_html(j.get("job_description"))[:500],
                "url": str(j.get("job_apply_link") or "").strip(),
                "postedAt": j.get("job_posted_at_datetime_utc") or None,
                "source": str(j.get("job_publisher") or "Web").strip(),
            }
        )
    return out


def merge_live_jobs(lists: list[list[dict[str, Any]]], now_ts: float | None = None) -> list[dict[str, Any]]:
    now = now_ts if now_ts is not None else time.time()
    cutoff = now - MAX_AGE_DAYS * 86400.0
    seen: set[str] = set()
    merged: list[dict[str, Any]] = []

    for lst in lists:
        for j in lst:
            url = str(j.get("url") or "").strip()
            title = str(j.get("title") or "").strip()
            if not title or not re.match(r"^https?://", url, re.IGNORECASE):
                continue
            pts = _parse_iso_ts(j.get("postedAt"))
            if pts is not None and pts < cutoff:
                continue
            city = str(j.get("location") or "").split(",")[0]
            dedup_raw = f"{title}|{j.get('company') or ''}|{city}".lower()
            dedup_key = _ALNUM_PIPE_RE.sub("", dedup_raw)
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            item = dict(j)
            item["job_id"] = "live_" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]
            item["posted"] = item.get("postedAt")
            item["snippet"] = item.get("description") or ""
            item["_posted_ts"] = pts or 0.0
            merged.append(item)

    merged.sort(key=lambda x: x["_posted_ts"], reverse=True)
    for item in merged:
        item.pop("_posted_ts", None)
    return merged


def search_live_jobs(q: str = "software developer", location: str = "", remote: bool = False) -> list[dict[str, Any]]:
    cache_key = json.dumps({"q": q.lower(), "location": location.lower(), "remote": bool(remote)}, sort_keys=True)
    now = time.time()
    with _CACHE_LOCK:
        hit = _CACHE.get(cache_key)
        if hit and (now - hit[0]) < CACHE_SECONDS:
            return [dict(x) for x in hit[1]]

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_adzuna = pool.submit(fetch_adzuna_india, q, location, remote)
        f_jsearch = pool.submit(fetch_jsearch_india, q, location, remote)
        lists: list[list[dict[str, Any]]] = []
        for fut in (f_adzuna, f_jsearch):
            try:
                res = fut.result(timeout=9.0)
                if res:
                    lists.append(res)
            except Exception:
                continue

    if not lists and not has_live_job_keys():
        raise RuntimeError("No live job source configured.")

    jobs = merge_live_jobs(lists, now_ts=now)
    with _CACHE_LOCK:
        if len(_CACHE) > 200:
            _CACHE.clear()
        _CACHE[cache_key] = (now, jobs)
    return [dict(x) for x in jobs]

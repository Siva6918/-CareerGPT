"""GitHub public stats integration (official REST + optional GraphQL)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


def _get_json(url: str, headers: dict[str, str]) -> Any:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_stats(username: str) -> dict[str, Any]:
    """Fetch public GitHub profile, repos, stars, and top languages."""
    handle = username.strip()
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "CareerGPT-App",
    }
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    user_data = _get_json(f"https://api.github.com/users/{handle}", headers)
    repos = _get_json(
        f"https://api.github.com/users/{handle}/repos?sort=updated&per_page=100",
        headers,
    )

    total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
    lang_counts: dict[str, int] = {}
    for r in repos:
        lang = r.get("language")
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1

    top_languages = [
        {"name": k, "count": v}
        for k, v in sorted(lang_counts.items(), key=lambda x: x[1], reverse=True)[:6]
    ]
    pinned_repos = [
        {
            "name": r.get("name"),
            "description": r.get("description") or "",
            "stars": int(r.get("stargazers_count", 0)),
            "language": r.get("language") or "Other",
            "url": r.get("html_url"),
        }
        for r in sorted(repos, key=lambda x: int(x.get("stargazers_count", 0)), reverse=True)[:4]
    ]

    return {
        "platform": "github",
        "username": handle,
        "official_api": True,
        "public_repos": int(user_data.get("public_repos", len(repos))),
        "followers": int(user_data.get("followers", 0)),
        "total_stars": total_stars,
        "top_languages": top_languages,
        "pinned_repos": pinned_repos,
        "contributions": [],
    }

"""Codeforces official public API integration."""

from __future__ import annotations

import json
import urllib.request
from typing import Any


def _cf_get(endpoint: str) -> Any:
    req = urllib.request.Request(
        f"https://codeforces.com/api/{endpoint}",
        headers={"User-Agent": "CareerGPT-App"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("status") != "OK":
        raise RuntimeError(data.get("comment") or "Codeforces API error")
    return data["result"]


def fetch_stats(username: str) -> dict[str, Any]:
    """Fetch Codeforces rating, max rating, rank, rating history, and solved count."""
    handle = username.strip()
    info = _cf_get(f"user.info?handles={handle}")[0]
    rating_hist = _cf_get(f"user.rating?handle={handle}")
    submissions = _cf_get(f"user.status?handle={handle}&from=1&count=300")

    solved_keys = {
        f"{sub.get('problem', {}).get('contestId')}-{sub.get('problem', {}).get('index')}"
        for sub in submissions
        if sub.get("verdict") == "OK"
    }

    history = [
        {
            "contest": item.get("contestName", ""),
            "rating": int(item.get("newRating", 0)),
            "time": int(item.get("ratingUpdateTimeSeconds", 0)),
        }
        for item in rating_hist[-15:]
    ]

    return {
        "platform": "codeforces",
        "username": handle,
        "official_api": True,
        "rating": int(info.get("rating", 0)),
        "max_rating": int(info.get("maxRating", 0)),
        "rank": info.get("rank", "unrated"),
        "max_rank": info.get("maxRank", "unrated"),
        "solved_count": len(solved_keys),
        "rating_history": history,
    }

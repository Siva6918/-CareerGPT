"""LeetCode public GraphQL integration (unofficial; wrapped for safe fallback)."""

from __future__ import annotations

import json
import urllib.request
from typing import Any

LEETCODE_QUERY = """
query getUserProfile($username: String!) {
  matchedUser(username: $username) {
    username
    profile { ranking }
    submitStatsGlobal {
      acSubmissionNum { difficulty count }
    }
    badges { id displayName }
  }
  userContestRanking(username: $username) {
    rating
    globalRanking
  }
}
"""


def fetch_stats(username: str) -> dict[str, Any]:
    """Fetch public LeetCode profile via GraphQL with a strict 10s timeout."""
    handle = username.strip()
    payload = json.dumps(
        {"query": LEETCODE_QUERY, "variables": {"username": handle}}
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://leetcode.com/graphql",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "CareerGPT-App",
            "Referer": "https://leetcode.com/",
        },
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    matched = (data.get("data") or {}).get("matchedUser")
    if not matched:
        raise RuntimeError(f"LeetCode user '{handle}' not found")

    counts = {"All": 0, "Easy": 0, "Medium": 0, "Hard": 0}
    for row in (matched.get("submitStatsGlobal") or {}).get("acSubmissionNum") or []:
        diff = row.get("difficulty")
        if diff in counts:
            counts[diff] = int(row.get("count", 0))

    contest = (data.get("data") or {}).get("userContestRanking") or {}
    badges = [b.get("displayName") for b in (matched.get("badges") or []) if b.get("displayName")]

    return {
        "platform": "leetcode",
        "username": handle,
        "official_api": False,
        "total_solved": counts["All"],
        "easy": counts["Easy"],
        "medium": counts["Medium"],
        "hard": counts["Hard"],
        "contest_rating": round(float(contest.get("rating", 0) or 0), 1),
        "global_rank": int((matched.get("profile") or {}).get("ranking") or 0),
        "badges": badges[:6],
        "topics": [],
        "heatmap": [],
    }

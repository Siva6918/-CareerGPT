"""Coding platform integrations (public usernames only, 10s timeout)."""

from __future__ import annotations

from .codeforces import fetch_stats as fetch_codeforces
from .github import fetch_stats as fetch_github
from .leetcode import fetch_stats as fetch_leetcode

PLATFORM_FETCHERS = {
    "github": fetch_github,
    "codeforces": fetch_codeforces,
    "leetcode": fetch_leetcode,
}

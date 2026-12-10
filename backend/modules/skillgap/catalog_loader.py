"""Loader for curated learning_resources.json (no invented URLs)."""

from __future__ import annotations

import json
import threading
import urllib.parse
from pathlib import Path
from typing import Any

_CATALOG_LOCK = threading.Lock()
_CATALOG_CACHE: dict[str, Any] | None = None


def get_catalog() -> dict[str, Any]:
    """Return {'by_skill': {lower_skill: entry}, 'by_id': {res_id: resource}, 'items': [...]}."""
    global _CATALOG_CACHE
    if _CATALOG_CACHE is not None:
        return _CATALOG_CACHE
    with _CATALOG_LOCK:
        if _CATALOG_CACHE is None:
            path = Path(__file__).resolve().parent / "catalog" / "learning_resources.json"
            items = json.loads(path.read_text(encoding="utf-8"))
            by_skill: dict[str, dict[str, Any]] = {}
            by_id: dict[str, dict[str, Any]] = {}
            for entry in items:
                by_skill[entry["skill"].strip().lower()] = entry
                for res in entry.get("resources", []):
                    by_id[res["id"]] = res
            _CATALOG_CACHE = {"items": items, "by_skill": by_skill, "by_id": by_id}
    return _CATALOG_CACHE


def get_skill_meta(skill_name: str) -> dict[str, Any]:
    """Return catalog metadata for a skill, or a safe search-link fallback if uncatalogued."""
    cat = get_catalog()
    entry = cat["by_skill"].get((skill_name or "").strip().lower())
    if entry is not None:
        return entry
    q = urllib.parse.quote_plus(f"{skill_name} tutorial documentation")
    fallback_id = f"search_{urllib.parse.quote_plus(skill_name.lower())}"
    return {
        "skill": skill_name,
        "category": "tool",
        "ecosystem": "neutral",
        "est_hours": 10,
        "prerequisites": [],
        "projects": [f"Build a small hands-on mini-project applying {skill_name}."],
        "resources": [
            {
                "id": fallback_id,
                "title": f"Search for {skill_name} tutorials",
                "provider": "Web Search",
                "type": "practice",
                "url": f"https://www.google.com/search?q={q}",
            }
        ],
    }


def resolve_resources(resource_ids: list[str], skill_name: str | None = None) -> list[dict[str, Any]]:
    cat = get_catalog()
    out: list[dict[str, Any]] = []
    for rid in resource_ids:
        if rid in cat["by_id"]:
            out.append(cat["by_id"][rid])
        elif rid.startswith("search_") and skill_name:
            out.extend(get_skill_meta(skill_name)["resources"])
    return out

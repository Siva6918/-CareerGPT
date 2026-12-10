"""Career Tracks & O*NET roles search service and routes."""

from __future__ import annotations

import re
import threading
from typing import Any

import numpy as np
from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import jwt_required

from app.extensions import get_db
from modules.resume.tracks import CURATED_TRACKS, get_track_requirements
from modules.skills.mapper import get_skills_mapper

roles_bp = Blueprint("roles", __name__)

FALLBACK_ROLES: list[dict[str, Any]] = [
    {"soc_code": "15-1252.00", "title": "Software Developers", "is_tech": True},
    {"soc_code": "15-1254.00", "title": "Web Developers", "is_tech": True},
    {"soc_code": "15-1253.00", "title": "Software Quality Assurance Analysts and Testers", "is_tech": True},
    {"soc_code": "15-1255.00", "title": "Web and Digital Interface Designers", "is_tech": True},
    {"soc_code": "15-2051.00", "title": "Data Scientists", "is_tech": True},
    {"soc_code": "15-1243.00", "title": "Database Architects", "is_tech": True},
    {"soc_code": "15-1242.00", "title": "Database Administrators", "is_tech": True},
    {"soc_code": "15-1212.00", "title": "Information Security Analysts", "is_tech": True},
    {"soc_code": "15-1241.00", "title": "Computer Network Architects", "is_tech": True},
    {"soc_code": "15-1244.00", "title": "Network and Computer Systems Administrators", "is_tech": True},
    {"soc_code": "15-1211.00", "title": "Computer Systems Analysts", "is_tech": True},
    {"soc_code": "15-1221.00", "title": "Computer and Information Research Scientists", "is_tech": True},
    {"soc_code": "17-2061.00", "title": "Computer Hardware Engineers", "is_tech": True},
]

_SEM_LOCK = threading.Lock()
_TITLE_CACHE: tuple[list[dict[str, Any]], np.ndarray] | None = None


def _get_track_items(models_dir: str | None) -> list[dict[str, Any]]:
    reqs = get_track_requirements(models_dir)
    items: list[dict[str, Any]] = []
    for trk in CURATED_TRACKS:
        meta = reqs.get(trk["id"], {})
        items.append({
            "kind": "track",
            "id": trk["id"],
            "soc_code": f"track:{trk['id']}",
            "title": trk["track"],
            "aliases": trk["aliases"],
            "n_postings": meta.get("n_postings", 0),
            "is_tech": True,
        })
    return items


def _get_semantic_catalog(models_dir: str | None, db: Any) -> tuple[list[dict[str, Any]], np.ndarray]:
    global _TITLE_CACHE
    if _TITLE_CACHE is not None:
        return _TITLE_CACHE
    with _SEM_LOCK:
        if _TITLE_CACHE is not None:
            return _TITLE_CACHE
        tracks = _get_track_items(models_dir)
        onet_items: list[dict[str, Any]] = []
        if db is not None:
            try:
                onet_items = list(
                    db["onet_roles"].find(
                        {},
                        {"_id": 0, "soc_code": 1, "title": 1, "is_tech": 1},
                    ).limit(1200)
                )
            except Exception:
                onet_items = []
        if not onet_items:
            onet_items = list(FALLBACK_ROLES)

        for o in onet_items:
            o.setdefault("kind", "onet")
        catalog = tracks + onet_items
        texts = [
            f"{c['title']} {' '.join(c.get('aliases', []))}".strip()
            for c in catalog
        ]
        vecs = get_skills_mapper(models_dir).encode_texts(texts)
        _TITLE_CACHE = (catalog, vecs)
        return _TITLE_CACHE


def search_roles(query: str, models_dir: str | None = None) -> list[dict[str, Any]]:
    q = query.strip()
    q_low = q.lower()
    db = get_db()
    tracks = _get_track_items(models_dir)

    if not q:
        onet_list = list(FALLBACK_ROLES)
        if db is not None:
            try:
                db_tech = list(
                    db["onet_roles"].find(
                        {"is_tech": True},
                        {"_id": 0, "soc_code": 1, "title": 1, "is_tech": 1},
                    ).limit(15)
                )
                if db_tech:
                    onet_list = db_tech
            except Exception:
                pass
        for o in onet_list:
            o["kind"] = "onet"
        return tracks + onet_list

    # 1. Match Career Tracks by title or aliases
    matched_tracks = []
    for t in tracks:
        haystack = " ".join([t["title"], *t.get("aliases", [])]).lower()
        if q_low in haystack or any(tok in haystack for tok in q_low.split() if len(tok) >= 3):
            matched_tracks.append({k: v for k, v in t.items() if k != "aliases"})

    # 2. Match O*NET roles by title, soc_code, or alt_titles (tech roles ranked first)
    matched_onet: list[dict[str, Any]] = []
    if db is not None:
        try:
            regex = {"$regex": re.escape(q), "$options": "i"}
            cursor = db["onet_roles"].find(
                {"$or": [{"title": regex}, {"soc_code": regex}, {"alt_titles": regex}]},
                {"_id": 0, "soc_code": 1, "title": 1, "is_tech": 1},
            )
            matched_onet = list(cursor.limit(30))
        except Exception:
            matched_onet = []

    if not matched_onet:
        matched_onet = [
            dict(r)
            for r in FALLBACK_ROLES
            if q_low in r["title"].lower() or q_low in r["soc_code"].lower()
        ]

    for o in matched_onet:
        o["kind"] = "onet"
    matched_onet.sort(key=lambda x: (not bool(x.get("is_tech")), x["title"]))

    combined = matched_tracks + matched_onet[:20]

    # 3. Semantic fallback over titles when exact/alias matches are sparse
    if len(combined) < 3:
        try:
            catalog, vecs = _get_semantic_catalog(models_dir, db)
            q_vec = get_skills_mapper(models_dir).encode_texts([q])[0]
            sims = vecs @ q_vec
            seen_codes = {item["soc_code"] for item in combined}
            ranked = np.argsort(-sims)
            sem_tracks = []
            sem_onet = []
            for idx in ranked[:25]:
                score = float(sims[int(idx)])
                if score < 0.36:
                    break
                item = catalog[int(idx)]
                if item["soc_code"] in seen_codes:
                    continue
                seen_codes.add(item["soc_code"])
                clean_item = {k: v for k, v in item.items() if k != "aliases"}
                if clean_item.get("kind") == "track":
                    sem_tracks.append(clean_item)
                else:
                    sem_onet.append(clean_item)
            sem_onet.sort(key=lambda x: (not bool(x.get("is_tech")), x["title"]))
            combined.extend(sem_tracks + sem_onet[:10])
        except Exception:
            pass

    return combined[:25]


@roles_bp.get("/roles")
@jwt_required()
def list_roles():
    q = request.args.get("q", "")
    models_dir = current_app.config.get("MODELS_DIR")
    return jsonify(search_roles(q, models_dir=models_dir)), 200

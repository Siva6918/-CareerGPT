"""O*NET roles search service and routes."""

from __future__ import annotations

import re
from typing import Any

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from app.extensions import get_db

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
    {"soc_code": "15-1231.00", "title": "Computer Network Support Specialists", "is_tech": True},
    {"soc_code": "15-1232.00", "title": "Computer User Support Specialists", "is_tech": True},
    {"soc_code": "15-1221.00", "title": "Computer and Information Research Scientists", "is_tech": True},
    {"soc_code": "17-2061.00", "title": "Computer Hardware Engineers", "is_tech": True},
]


def search_roles(query: str) -> list[dict[str, Any]]:
    q = query.strip()
    db = get_db()
    if db is not None:
        try:
            filter_doc: dict[str, Any] = {}
            if q:
                regex = {"$regex": re.escape(q), "$options": "i"}
                filter_doc = {"$or": [{"title": regex}, {"soc_code": regex}, {"alt_titles": regex}]}
            cursor = db["onet_roles"].find(
                filter_doc,
                {"_id": 0, "soc_code": 1, "title": 1, "is_tech": 1},
            )
            results = list(cursor.limit(25))
            if results or q:
                if results:
                    return results
        except Exception:
            pass

    if not q:
        return FALLBACK_ROLES
    q_low = q.lower()
    return [r for r in FALLBACK_ROLES if q_low in r["title"].lower() or q_low in r["soc_code"].lower()]


@roles_bp.get("/roles")
@jwt_required()
def list_roles():
    q = request.args.get("q", "")
    return jsonify(search_roles(q)), 200

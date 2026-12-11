"""Resume ATS persistence, GridFS file storage, and analysis service."""

from __future__ import annotations

import hashlib
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import gridfs

from app.extensions import get_db
from modules.resume.config import MIN_JD_WORDS
from modules.resume.parser import ResumeParseError, parse_resume_bytes
from modules.resume.scorer import build_jd_target, build_role_target, build_track_target, score_resume
from modules.skills.mapper import get_skills_mapper


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _gridfs_bucket(db: Any):
    if hasattr(db, "client"):
        return gridfs.GridFSBucket(db, bucket_name="resume_files")
    return None


def _store_file(db: Any, owner_id: str, filename: str, content_type: str, raw_bytes: bytes, sha256: str) -> str:
    bucket = _gridfs_bucket(db)
    if bucket is not None:
        file_id = bucket.upload_from_stream(
            filename,
            raw_bytes,
            metadata={
                "owner_id": owner_id,
                "filename": filename,
                "content_type": content_type,
                "size": len(raw_bytes),
                "sha256": sha256,
                "uploaded_at": _now_iso(),
            },
        )
        return str(file_id)
    fid = f"gfs_{uuid.uuid4().hex[:12]}"
    db["resume_files_mem"].insert_one({
        "file_id": fid,
        "owner_id": owner_id,
        "filename": filename,
        "content_type": content_type,
        "data": raw_bytes,
    })
    return fid


def _read_file(db: Any, owner_id: str, file_id: str) -> tuple[bytes, str, str] | None:
    bucket = _gridfs_bucket(db)
    if bucket is not None:
        from bson import ObjectId

        try:
            oid = ObjectId(file_id)
            grid_out = bucket.open_download_stream(oid)
        except Exception:
            return None
        meta = grid_out.metadata or {}
        if meta.get("owner_id") != owner_id:
            return None
        return grid_out.read(), meta.get("filename", "resume.pdf"), meta.get("content_type", "application/pdf")

    doc = db["resume_files_mem"].find_one({"file_id": file_id, "owner_id": owner_id})
    if not doc:
        return None
    return doc["data"], doc["filename"], doc["content_type"]


def _delete_file(db: Any, file_id: str) -> None:
    bucket = _gridfs_bucket(db)
    if bucket is not None:
        from bson import ObjectId

        try:
            bucket.delete(ObjectId(file_id))
        except Exception:
            pass
        return
    if hasattr(db["resume_files_mem"], "delete_many"):
        db["resume_files_mem"].delete_many({"file_id": file_id})


def analyze_resume(
    user_id: str,
    raw_bytes: bytes | None,
    filename: str | None,
    content_type: str | None,
    resume_id: str | None,
    target_role_soc: str | None,
    jd_text: str | None,
    models_dir: str | None = None,
) -> dict[str, Any]:
    db = get_db()
    if db is None:
        raise RuntimeError("Database unavailable")

    if models_dir is None:
        models_dir = os.getenv("MODELS_DIR", "../resources/models")

    if jd_text and jd_text.strip():
        if len(jd_text.split()) < MIN_JD_WORDS:
            raise ResumeParseError(
                "JD_TOO_SHORT",
                f"Job description must be at least {MIN_JD_WORDS} words.",
                status=400,
                fields={"jd_text": f"at least {MIN_JD_WORDS} words required"},
            )
        target = build_jd_target(jd_text.strip(), models_dir)
    else:
        soc = (target_role_soc or "").strip()
        if not soc:
            prof = db["profiles"].find_one({"user_id": user_id}, {"_id": 0, "target_role_soc": 1})
            soc = (prof or {}).get("target_role_soc", "").strip()
        if not soc:
            raise ResumeParseError(
                "VALIDATION_ERROR",
                "Provide target_role_soc, jd_text, or set a target role in your profile.",
                status=400,
                fields={"target_role_soc": "required"},
            )
        if soc.startswith("track:") or build_track_target(soc, models_dir) is not None:
            target = build_track_target(soc, models_dir)
        else:
            target = build_role_target(soc, db, models_dir)
        if not target:
            raise ResumeParseError(
                "ROLE_NOT_FOUND",
                f"Target role '{soc}' was not found.",
                status=404,
                fields={"target_role_soc": "unknown role or track"},
            )

    if resume_id:
        res_doc = db["resumes"].find_one({"id": resume_id, "owner_id": user_id}, {"_id": 0})
        if not res_doc:
            raise ResumeParseError("NOT_FOUND", "Resume not found.", status=404)
        parsed = {
            "safe_filename": res_doc["filename"],
            "kind": res_doc["kind"],
            "text": res_doc["text"],
            "sections": res_doc["sections"],
            "signals": res_doc["signals"],
            "detected_links": res_doc["detected_links"],
            "stats": res_doc["stats"],
        }
    else:
        if not raw_bytes or not filename:
            raise ResumeParseError("VALIDATION_ERROR", "Upload a resume file or pass resume_id.", status=400)
        sha256 = hashlib.sha256(raw_bytes).hexdigest()
        existing = db["resumes"].find_one({"owner_id": user_id, "sha256": sha256}, {"_id": 0})
        if existing:
            res_doc = existing
            parsed = {
                "safe_filename": res_doc["filename"],
                "kind": res_doc["kind"],
                "text": res_doc["text"],
                "sections": res_doc["sections"],
                "signals": res_doc["signals"],
                "detected_links": res_doc["detected_links"],
                "stats": res_doc["stats"],
            }
        else:
            parsed = parse_resume_bytes(raw_bytes, filename)
            mapper = get_skills_mapper(models_dir)
            extracted_skills = mapper.extract_skills(parsed["text"])
            file_id = _store_file(
                db,
                user_id,
                parsed["safe_filename"],
                content_type or "application/octet-stream",
                raw_bytes,
                sha256,
            )
            res_doc = {
                "id": f"res_{uuid.uuid4().hex[:12]}",
                "owner_id": user_id,
                "filename": parsed["safe_filename"],
                "kind": parsed["kind"],
                "size": len(raw_bytes),
                "sha256": sha256,
                "file_id": file_id,
                "text": parsed["text"],
                "sections": parsed["sections"],
                "signals": parsed["signals"],
                "detected_links": parsed["detected_links"],
                "stats": parsed["stats"],
                "extracted_skills": extracted_skills,
                "created_at": _now_iso(),
            }
            db["resumes"].insert_one(res_doc)

    scored = score_resume(parsed, target, models_dir)
    analysis_id = f"ana_{uuid.uuid4().hex[:12]}"
    created_at = _now_iso()
    analysis_doc = {
        "analysis_id": analysis_id,
        "resume_id": res_doc["id"],
        "owner_id": user_id,
        "target_mode": target["mode"],
        "target_label": target["label"],
        "target_role_soc": target["target_role_soc"],
        "created_at": created_at,
        "created_ts": time.time(),
        **scored,
    }
    db["resume_analyses"].insert_one(analysis_doc)

    all_user_analyses = list(
        db["resume_analyses"].find({"owner_id": user_id}, {"_id": 0, "analysis_id": 1, "created_ts": 1})
    )
    all_user_analyses.sort(key=lambda x: x.get("created_ts", 0), reverse=True)
    if len(all_user_analyses) > 20:
        stale_ids = [a["analysis_id"] for a in all_user_analyses[20:]]
        if hasattr(db["resume_analyses"], "delete_many"):
            db["resume_analyses"].delete_many({"owner_id": user_id, "analysis_id": {"$in": stale_ids}})

    db["users"].update_one(
        {"id": user_id},
        {"$set": {"latest_scores.ats": {"score": scored["ats_score"], "analysis_id": analysis_id, "resume_id": res_doc["id"], "at": created_at}}},
    )
    try:
        from modules.crs.service import recompute_and_store

        recompute_and_store(user_id, db)
    except Exception:
        pass
    try:
        from modules.mentor.service import on_event

        on_event(user_id, "ats", db)
    except Exception:
        pass

    return {k: v for k, v in analysis_doc.items() if k not in {"_id", "owner_id", "created_ts"}}


def list_resumes(user_id: str) -> list[dict[str, Any]]:
    db = get_db()
    if db is None:
        return []
    resumes = list(db["resumes"].find({"owner_id": user_id}, {"_id": 0, "text": 0}))
    analyses = list(db["resume_analyses"].find({"owner_id": user_id}, {"_id": 0, "analysis_id": 1, "resume_id": 1, "ats_score": 1, "target_label": 1, "created_at": 1, "created_ts": 1}))
    analyses.sort(key=lambda x: x.get("created_ts", 0), reverse=True)
    latest_by_res: dict[str, dict[str, Any]] = {}
    for a in analyses:
        latest_by_res.setdefault(a["resume_id"], a)

    out = []
    for r in resumes:
        lat = latest_by_res.get(r["id"])
        out.append({
            "resume_id": r["id"],
            "filename": r["filename"],
            "kind": r["kind"],
            "size": r["size"],
            "created_at": r["created_at"],
            "latest_score": lat["ats_score"] if lat else None,
            "latest_analysis_id": lat["analysis_id"] if lat else None,
            "latest_target": lat["target_label"] if lat else None,
        })
    return out


def get_resume_file_for_owner(user_id: str, resume_id: str) -> tuple[bytes, str, str] | None:
    db = get_db()
    if db is None:
        return None
    res_doc = db["resumes"].find_one({"id": resume_id, "owner_id": user_id}, {"_id": 0, "file_id": 1})
    if not res_doc:
        return None
    return _read_file(db, user_id, res_doc["file_id"])


def delete_resume_for_owner(user_id: str, resume_id: str) -> bool:
    db = get_db()
    if db is None:
        return False
    res_doc = db["resumes"].find_one({"id": resume_id, "owner_id": user_id}, {"_id": 0})
    if not res_doc:
        return False

    _delete_file(db, res_doc["file_id"])
    if hasattr(db["resumes"], "delete_many"):
        db["resumes"].delete_many({"id": resume_id, "owner_id": user_id})
    if hasattr(db["resume_analyses"], "delete_many"):
        db["resume_analyses"].delete_many({"resume_id": resume_id, "owner_id": user_id})

    user_doc = db["users"].find_one({"id": user_id}, {"_id": 0, "latest_scores": 1})
    lat_ats = ((user_doc or {}).get("latest_scores") or {}).get("ats") or {}
    if lat_ats.get("resume_id") == resume_id:
        db["users"].update_one({"id": user_id}, {"$set": {"latest_scores.ats": None}})
    return True


def get_analysis_for_owner(user_id: str, analysis_id: str) -> dict[str, Any] | None:
    db = get_db()
    if db is None:
        return None
    return db["resume_analyses"].find_one({"analysis_id": analysis_id, "owner_id": user_id}, {"_id": 0, "owner_id": 0, "created_ts": 0})


def get_history_for_owner(user_id: str) -> list[dict[str, Any]]:
    db = get_db()
    if db is None:
        return []
    docs = list(
        db["resume_analyses"].find(
            {"owner_id": user_id},
            {"_id": 0, "analysis_id": 1, "resume_id": 1, "target_label": 1, "ats_score": 1, "created_at": 1, "created_ts": 1},
        )
    )
    docs.sort(key=lambda x: x.get("created_ts", 0), reverse=True)
    for d in docs:
        d.pop("created_ts", None)
    return docs[:20]


def apply_skills_to_profile(user_id: str, resume_id: str, skills: list[str]) -> dict[str, Any] | None:
    db = get_db()
    if db is None:
        return None
    res_doc = db["resumes"].find_one({"id": resume_id, "owner_id": user_id}, {"_id": 0, "id": 1})
    if not res_doc:
        return None

    portfolio = db["portfolios"].find_one({"user_id": user_id}, {"_id": 0, "skills": 1}) or {}
    skills_dict = portfolio.get("skills") or {
        "Languages": [], "Frontend": [], "Backend": [], "Databases": [], "AI/ML": [], "Tools": [],
    }
    existing_lower = set()
    for grp_list in skills_dict.values():
        for item in grp_list:
            name = item if isinstance(item, str) else item.get("name", "")
            if name:
                existing_lower.add(name.lower())

    added = []
    tools_bucket = skills_dict.setdefault("Tools", [])
    for sk in skills:
        clean = sk.strip()
        if clean and clean.lower() not in existing_lower:
            existing_lower.add(clean.lower())
            tools_bucket.append({"name": clean, "from_resume": True})
            added.append(clean)

    db["portfolios"].update_one({"user_id": user_id}, {"$set": {"skills": skills_dict}}, upsert=True)
    return {"added": added, "skills": skills_dict}

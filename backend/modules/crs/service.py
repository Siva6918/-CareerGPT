"""Candidate Readiness Score (Module 5) service."""

from __future__ import annotations

import csv
import hashlib
import hmac
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.extensions import get_db
from modules.crs import config

logger = logging.getLogger(__name__)

_MODEL_CACHE: dict[str, Any] = {
    "path": None,
    "mtime": None,
    "pipeline": None,
    "model_info": None,
    "error": None,
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat()


def _parse_iso(val: Any) -> datetime | None:
    if not val or not isinstance(val, str):
        return None
    try:
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _is_stale(updated_at: str | None) -> bool:
    dt = _parse_iso(updated_at)
    if dt is None:
        return False
    return (_now() - dt).total_seconds() > config.STALE_DAYS * 86400


def load_crs_schema(schema_path: Path | None = None) -> dict[str, Any]:
    path = schema_path or config.SCHEMA_PATH
    return json.loads(path.read_text(encoding="utf-8"))


def compute_pseudo_id(user_id: str) -> str:
    secret = os.getenv("PILOT_HMAC_SECRET", "").strip()
    if not secret:
        secret = os.getenv("JWT_SECRET", "careergpt-dev-pilot-secret")
    return hmac.new(secret.encode("utf-8"), user_id.encode("utf-8"), hashlib.sha256).hexdigest()


def _read_model_info(results_path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {"trained_on_rows": None, "date": None, "cv_auc": None}
    if not results_path.exists():
        return info
    try:
        info["date"] = datetime.fromtimestamp(results_path.stat().st_mtime, tz=timezone.utc).date().isoformat()
        with results_path.open("r", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        best_auc = None
        for row in rows:
            val = row.get("roc_auc_mean") or row.get("cv_auc_mean")
            if val:
                auc = float(val)
                if best_auc is None or auc > best_auc:
                    best_auc = auc
            if row.get("trained_on_rows") and info["trained_on_rows"] is None:
                info["trained_on_rows"] = int(row["trained_on_rows"])
        if best_auc is not None:
            info["cv_auc"] = round(best_auc, 4)
    except Exception as exc:
        logger.warning("Could not parse multimodal results CSV: %s", exc)
    return info


def _extract_pipeline_features(pipe: Any, features_path: Path | None) -> list[str] | None:
    if features_path and features_path.exists():
        data = json.loads(features_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [str(x) for x in data]
        if isinstance(data, dict) and isinstance(data.get("features"), list):
            return [str(x) for x in data["features"]]
    if hasattr(pipe, "feature_names_in_"):
        return [str(x) for x in pipe.feature_names_in_]
    if hasattr(pipe, "named_steps"):
        for step in pipe.named_steps.values():
            if hasattr(step, "feature_names_in_"):
                return [str(x) for x in step.feature_names_in_]
    return None


def load_trained_model(
    model_path: Path | None = None,
    features_path: Path | None = None,
    results_path: Path | None = None,
    schema_path: Path | None = None,
) -> tuple[Any | None, dict[str, Any] | None, str | None]:
    m_path = model_path or config.MULTIMODAL_MODEL_PATH
    f_path = features_path or config.MULTIMODAL_FEATURES_PATH
    r_path = results_path or config.MULTIMODAL_RESULTS_PATH

    if not m_path.exists():
        return None, None, None

    mtime = m_path.stat().st_mtime
    if _MODEL_CACHE["path"] == str(m_path) and _MODEL_CACHE["mtime"] == mtime:
        return _MODEL_CACHE["pipeline"], _MODEL_CACHE["model_info"], _MODEL_CACHE["error"]

    schema = load_crs_schema(schema_path)
    schema_features = [f["name"] for f in schema["features"]]

    try:
        pipe = joblib.load(m_path)
    except Exception as exc:
        err = f"Failed to load CRS multimodal model: {exc}"
        logger.error(err)
        _MODEL_CACHE.update({"path": str(m_path), "mtime": mtime, "pipeline": None, "model_info": None, "error": err})
        return None, None, err

    model_features = _extract_pipeline_features(pipe, f_path)
    if model_features is not None and list(model_features) != schema_features:
        err = f"CRS model feature mismatch: expected {schema_features}, got {model_features}"
        logger.error(err)
        _MODEL_CACHE.update({"path": str(m_path), "mtime": mtime, "pipeline": None, "model_info": None, "error": err})
        return None, None, err

    info = _read_model_info(r_path)
    _MODEL_CACHE.update({"path": str(m_path), "mtime": mtime, "pipeline": pipe, "model_info": info, "error": None})
    return pipe, info, None


def _find_user(db: Any, user_id: str) -> dict[str, Any]:
    doc = db["users"].find_one({"id": user_id}, {"_id": 0, "latest_scores": 1})
    if not doc:
        doc = db["users"].find_one({"user_id": user_id}, {"_id": 0, "latest_scores": 1})
    return doc or {}


def _latest_doc(db: Any, collection: str, query: dict[str, Any], sort_key: str) -> dict[str, Any] | None:
    docs = list(db[collection].find(query, {"_id": 0}))
    if not docs:
        return None
    docs.sort(key=lambda d: str(d.get(sort_key) or ""), reverse=True)
    return docs[0]


def _sum_coding_solved(db: Any, user_id: str, profile: dict[str, Any]) -> tuple[int | None, str | None]:
    stats_docs = list(db["coding_stats"].find({"user_id": user_id}, {"_id": 0}))
    total = 0
    found = False
    latest_at: str | None = None
    for doc in stats_docs:
        data = doc.get("data") or {}
        solved = data.get("total_solved") or data.get("problems_solved")
        if solved is not None:
            total += int(solved)
            found = True
        ts = doc.get("fetched_at") or doc.get("updated_at")
        if ts and (latest_at is None or str(ts) > latest_at):
            latest_at = str(ts)
    if not found and profile.get("coding_solved") is not None:
        return int(profile["coding_solved"]), profile.get("updated_at")
    return (total if found else None), latest_at


def extract_features(user_id: str, db: Any) -> tuple[dict[str, dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Return (core+optional feature dicts, raw_schema_values, profile_doc)."""
    if db is None:
        empty_features = {
            k: {
                "value": None,
                "raw_value": None,
                "available": False,
                "source": config.FEATURE_META[k]["source"],
                "updated_at": None,
                "stale": False,
            }
            for k in (*config.CORE_FEATURES, "coding_solved")
        }
        return empty_features, {}, {}

    user_doc = _find_user(db, user_id)
    latest = user_doc.get("latest_scores") or {}
    profile = db["profiles"].find_one({"user_id": user_id}, {"_id": 0}) or {}

    # 1. ATS score
    ats_entry = latest.get("ats")
    if not ats_entry:
        ra = _latest_doc(db, "resume_analyses", {"owner_id": user_id}, "created_at")
        if ra and ra.get("ats_score") is not None:
            ats_entry = {"score": ra["ats_score"], "at": ra.get("created_at")}
    ats_raw = float(ats_entry["score"]) if ats_entry and ats_entry.get("score") is not None else None
    ats_at = ats_entry.get("at") if ats_entry else None

    # 2. Interview answer quality & composure
    iv_entry = latest.get("interview")
    if not iv_entry:
        sess = _latest_doc(db, "interview_sessions", {"owner_id": user_id, "status": "finished"}, "finished_at")
        if sess:
            iv_entry = {
                "answer_quality": sess.get("answer_quality"),
                "dimension_means": sess.get("dimension_means"),
                "composure": sess.get("composure"),
                "at": sess.get("finished_at") or sess.get("created_at"),
            }
    dim_means = (iv_entry or {}).get("dimension_means") or {}
    aq_pct = (iv_entry or {}).get("answer_quality")
    aq_norm = config.normalize_answer_quality(dim_means, aq_pct)
    iv_at = (iv_entry or {}).get("at")

    comp_raw = (iv_entry or {}).get("composure")
    comp_norm = config.normalize_composure(comp_raw)

    # 3. Skill readiness
    sg_entry = latest.get("skillgap")
    if not sg_entry:
        sg = _latest_doc(db, "skillgap_analyses", {"user_id": user_id}, "created_at")
        if sg and sg.get("gap_ratio") is not None:
            sg_entry = {"gap_ratio": sg["gap_ratio"], "at": sg.get("created_at")}
    gap_raw = float(sg_entry["gap_ratio"]) if sg_entry and sg_entry.get("gap_ratio") is not None else None
    sg_norm = config.normalize_skill_readiness(gap_raw) if gap_raw is not None else None
    sg_at = (sg_entry or {}).get("at")

    # 4. Academics
    cgpa_raw = profile.get("cgpa")
    backlogs_raw = int(profile.get("backlogs") or 0)
    internships_raw = int(profile.get("internships") or 0)
    acad_at = profile.get("updated_at")
    acad_norm = (
        config.normalize_academics(float(cgpa_raw), backlogs_raw, internships_raw)
        if cgpa_raw is not None
        else None
    )

    # 5. Optional coding_solved
    coding_raw, coding_at = _sum_coding_solved(db, user_id, profile)

    features: dict[str, dict[str, Any]] = {
        "ats_score": {
            "value": config.normalize_ats(ats_raw) if ats_raw is not None else None,
            "raw_value": round(ats_raw, 1) if ats_raw is not None else None,
            "available": ats_raw is not None,
            "source": config.FEATURE_META["ats_score"]["source"],
            "updated_at": ats_at,
            "stale": _is_stale(ats_at),
        },
        "answer_quality": {
            "value": aq_norm,
            "raw_value": round(aq_norm * 100, 1) if aq_norm is not None else None,
            "available": aq_norm is not None,
            "source": config.FEATURE_META["answer_quality"]["source"],
            "updated_at": iv_at,
            "stale": _is_stale(iv_at),
        },
        "composure": {
            "value": comp_norm,
            "raw_value": round(float(comp_raw), 1) if comp_raw is not None else None,
            "available": comp_norm is not None,
            "source": config.FEATURE_META["composure"]["source"],
            "updated_at": iv_at if comp_norm is not None else None,
            "stale": _is_stale(iv_at) if comp_norm is not None else False,
        },
        "skill_readiness": {
            "value": sg_norm,
            "raw_value": round(sg_norm * 100, 1) if sg_norm is not None else None,
            "available": sg_norm is not None,
            "source": config.FEATURE_META["skill_readiness"]["source"],
            "updated_at": sg_at,
            "stale": _is_stale(sg_at),
        },
        "academics": {
            "value": acad_norm,
            "raw_value": {
                "cgpa": float(cgpa_raw),
                "backlogs": backlogs_raw,
                "internships": internships_raw,
            }
            if cgpa_raw is not None
            else None,
            "available": acad_norm is not None,
            "source": config.FEATURE_META["academics"]["source"],
            "updated_at": acad_at,
            "stale": _is_stale(acad_at),
        },
        "coding_solved": {
            "value": coding_raw,
            "raw_value": coding_raw,
            "available": coding_raw is not None,
            "source": config.FEATURE_META["coding_solved"]["source"],
            "updated_at": coding_at,
            "stale": _is_stale(coding_at),
        },
    }

    fallback_dim = round(float(aq_pct) / 10.0, 2) if aq_pct is not None else None
    raw_schema_values = {
        "ats_score": ats_raw,
        "answer_correctness": float(dim_means["correctness"]) if dim_means.get("correctness") is not None else fallback_dim,
        "answer_completeness": float(dim_means["completeness"]) if dim_means.get("completeness") is not None else fallback_dim,
        "answer_relevance": float(dim_means["relevance"]) if dim_means.get("relevance") is not None else fallback_dim,
        "answer_clarity": float(dim_means["clarity"]) if dim_means.get("clarity") is not None else fallback_dim,
        "composure": float(comp_raw) if comp_raw is not None else None,
        "skill_gap_ratio": gap_raw,
        "cgpa": float(cgpa_raw) if cgpa_raw is not None else None,
        "internships": internships_raw if cgpa_raw is not None else None,
        "backlogs": backlogs_raw if cgpa_raw is not None else None,
        "coding_solved": coding_raw,
    }
    return features, raw_schema_values, profile


def _build_explanation(
    crs: int | None,
    features: dict[str, dict[str, Any]],
    missing_inputs: list[dict[str, Any]],
) -> str:
    avail = [k for k in config.CORE_FEATURES if features[k]["available"]]
    if crs is None:
        needed = config.MIN_CORE_FEATURES - len(avail)
        labels = [m["label"] for m in missing_inputs[:2]]
        hint = " and ".join(labels) if labels else "more modules"
        return f"Complete at least {needed} more assessment module(s) ({hint}) to unlock your Candidate Readiness Score."

    strongest = max(avail, key=lambda k: features[k]["value"])
    weakest = min(avail, key=lambda k: features[k]["value"])
    s_label = config.FEATURE_META[strongest]["label"]
    w_label = config.FEATURE_META[weakest]["label"]
    if strongest == weakest:
        return f"Your readiness is {crs}. Your {s_label} score is currently your primary measured area."
    return (
        f"Your readiness is {crs}. Your {s_label} is your strongest area; "
        f"your {w_label} is pulling the readiness score down most."
    )


def _compute_provisional(features: dict[str, dict[str, Any]]) -> tuple[int | None, list[dict[str, Any]], list[dict[str, Any]]]:
    avail = [k for k in config.CORE_FEATURES if features[k]["available"]]
    if len(avail) < config.MIN_CORE_FEATURES:
        return None, [], []

    total_w = sum(config.PROVISIONAL_WEIGHTS[k] for k in avail)
    crs = round(100.0 * sum(config.PROVISIONAL_WEIGHTS[k] * features[k]["value"] for k in avail) / total_w)
    crs = max(0, min(100, int(crs)))

    contributions: list[dict[str, Any]] = []
    improve_actions: list[dict[str, Any]] = []
    for k in avail:
        w_share = config.PROVISIONAL_WEIGHTS[k] / total_w
        val = float(features[k]["value"])
        pts = round(100.0 * w_share * val, 1)
        contributions.append(
            {
                "feature": k,
                "label": config.FEATURE_META[k]["label"],
                "value": round(val * 100, 1),
                "weight_pct": round(100.0 * w_share, 1),
                "points": pts,
                "delta_pct": pts,
            }
        )
        gain = round(max(0.0, (0.8 - val) * w_share * 100.0), 1)
        if gain > 0.5:
            improve_actions.append(
                {
                    "feature": k,
                    "type": "improve",
                    "potential_gain": gain,
                    "action": {
                        "label": config.FEATURE_META[k]["cta"],
                        "route": config.FEATURE_META[k]["route"],
                    },
                }
            )

    contributions.sort(key=lambda c: c["points"], reverse=True)
    improve_actions.sort(key=lambda a: a["potential_gain"], reverse=True)
    return crs, contributions, improve_actions[:2]


def _compute_trained(
    pipe: Any,
    schema_features: list[str],
    raw_schema_values: dict[str, Any],
    features: dict[str, dict[str, Any]],
) -> tuple[int, list[dict[str, Any]], list[dict[str, Any]]]:
    row = [raw_schema_values.get(name) for name in schema_features]
    df = pd.DataFrame([row], columns=schema_features)
    prob = float(pipe.predict_proba(df)[0][1])
    crs = max(0, min(100, int(round(100.0 * prob))))

    # Linear contributions for LogisticRegression (coef * standardized value)
    contributions: list[dict[str, Any]] = []
    improve_actions: list[dict[str, Any]] = []

    model_est = pipe.named_steps.get("model") if hasattr(pipe, "named_steps") else None
    if model_est is not None and hasattr(model_est, "coef_"):
        x_scaled = pipe[:-1].transform(df)[0]
        coefs = model_est.coef_[0]
        raw_contribs = {name: float(coefs[i] * x_scaled[i]) for i, name in enumerate(schema_features)}

        grouped = {
            "ats_score": raw_contribs.get("ats_score", 0.0),
            "answer_quality": sum(
                raw_contribs.get(d, 0.0)
                for d in ("answer_correctness", "answer_completeness", "answer_relevance", "answer_clarity")
            ),
            "composure": raw_contribs.get("composure", 0.0),
            "skill_readiness": raw_contribs.get("skill_gap_ratio", 0.0),
            "academics": sum(raw_contribs.get(d, 0.0) for d in ("cgpa", "internships", "backlogs")),
        }
        for k, linear_val in grouped.items():
            pts = round(linear_val * 10.0, 1)
            contributions.append(
                {
                    "feature": k,
                    "label": config.FEATURE_META[k]["label"],
                    "value": round(float(features[k]["value"] or 0.0) * 100, 1),
                    "weight_pct": None,
                    "points": pts,
                    "delta_pct": pts,
                }
            )

        # Potential gain from +1 std shift along the beneficial direction
        scaler = pipe.named_steps.get("scaler")
        feature_groups = {
            "ats_score": [("ats_score", 1.0)],
            "answer_quality": [
                ("answer_correctness", 1.0),
                ("answer_completeness", 1.0),
                ("answer_relevance", 1.0),
                ("answer_clarity", 1.0),
            ],
            "composure": [("composure", 1.0)],
            "skill_readiness": [("skill_gap_ratio", -1.0)],
            "academics": [("cgpa", 1.0)],
        }
        for k, pairs in feature_groups.items():
            df_plus = df.copy()
            for fname, sign in pairs:
                idx = schema_features.index(fname)
                step = float(scaler.scale_[idx]) if scaler is not None and hasattr(scaler, "scale_") else 1.0
                if df_plus[fname].iloc[0] is not None and not pd.isna(df_plus[fname].iloc[0]):
                    df_plus.loc[0, fname] = float(df_plus[fname].iloc[0]) + sign * step
            new_crs = int(round(100.0 * float(pipe.predict_proba(df_plus)[0][1])))
            gain = round(max(0.0, float(new_crs - crs)), 1)
            if gain > 0:
                improve_actions.append(
                    {
                        "feature": k,
                        "type": "improve",
                        "potential_gain": gain,
                        "action": {
                            "label": config.FEATURE_META[k]["cta"],
                            "route": config.FEATURE_META[k]["route"],
                        },
                    }
                )
    else:
        _, contributions, improve_actions = _compute_provisional(features)

    contributions.sort(key=lambda c: c["points"], reverse=True)
    improve_actions.sort(key=lambda a: a["potential_gain"], reverse=True)
    return crs, contributions, improve_actions[:2]


def get_history(user_id: str, db: Any, limit: int = 20) -> list[dict[str, Any]]:
    if db is None:
        return []
    docs = list(db["crs_history"].find({"user_id": user_id}, {"_id": 0}))
    docs.sort(key=lambda d: str(d.get("created_at") or ""), reverse=True)
    sliced = docs[: max(1, min(100, int(limit)))]
    sliced.reverse()
    return [
        {
            "date": str(d.get("created_at") or "")[:10],
            "created_at": d.get("created_at"),
            "crs": d.get("crs"),
            "mode": d.get("mode"),
            "confidence": d.get("confidence"),
        }
        for d in sliced
    ]


def compute_crs(
    user_id: str,
    db: Any,
    model_path: Path | None = None,
    features_path: Path | None = None,
    results_path: Path | None = None,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    schema = load_crs_schema(schema_path)
    schema_features = [f["name"] for f in schema["features"]]
    required_features = [f["name"] for f in schema["features"] if f.get("required", True)]

    features, raw_schema_values, profile = extract_features(user_id, db)
    avail_core = [k for k in config.CORE_FEATURES if features[k]["available"]]
    n_avail = len(avail_core)
    confidence = "high" if n_avail >= 4 else ("medium" if n_avail == 3 else "low")

    missing_inputs = [
        {
            "feature": k,
            "label": config.FEATURE_META[k]["label"],
            "route": config.FEATURE_META[k]["route"],
            "description": config.FEATURE_META[k]["unlock"],
        }
        for k in config.CORE_FEATURES
        if not features[k]["available"]
    ]
    unlock_actions = [
        {
            "feature": m["feature"],
            "type": "unlock",
            "potential_gain": None,
            "action": {"label": m["description"], "route": m["route"]},
        }
        for m in missing_inputs
    ]

    pipe, model_info, model_error = load_trained_model(
        model_path=model_path,
        features_path=features_path,
        results_path=results_path,
        schema_path=schema_path,
    )

    mode = "provisional"
    fallback_reason: str | None = None
    if pipe is not None:
        missing_req = [name for name in required_features if raw_schema_values.get(name) is None]
        if not missing_req:
            mode = "trained"
            crs, contributions, improve_actions = _compute_trained(pipe, schema_features, raw_schema_values, features)
        else:
            fallback_reason = "missing_required_features"
            crs, contributions, improve_actions = _compute_provisional(features)
    else:
        if model_error:
            fallback_reason = model_error
        crs, contributions, improve_actions = _compute_provisional(features)

    band = config.get_band_label(crs)
    next_actions = (unlock_actions + improve_actions)[:3]
    explanation_text = _build_explanation(crs, features, missing_inputs)
    history = get_history(user_id, db, limit=20)

    result: dict[str, Any] = {
        "crs": crs,
        "band": band,
        "label": band or "Incomplete",
        "mode": mode,
        "confidence": confidence,
        "features": features,
        "contributions": contributions,
        "next_actions": next_actions,
        "missing_inputs": missing_inputs,
        "explanation_text": explanation_text,
        "history": history,
        "pilot_consent": bool(profile.get("pilot_consent", False)),
    }
    if mode == "trained" and model_info:
        result["model_info"] = model_info
    if fallback_reason:
        result["fallback_reason"] = fallback_reason
    return result


def _maybe_store_pilot_row(
    user_id: str,
    db: Any,
    profile: dict[str, Any],
    features: dict[str, dict[str, Any]],
    raw_schema_values: dict[str, Any],
    schema_path: Path | None = None,
) -> bool:
    if db is None or not profile.get("pilot_consent"):
        return False
    avail_core = sum(1 for k in config.CORE_FEATURES if features[k]["available"])
    if avail_core < config.MIN_PILOT_CORE_FEATURES:
        return False

    pseudo_id = compute_pseudo_id(user_id)
    existing = list(db["crs_training_rows"].find({"pseudo_id": pseudo_id}, {"_id": 0, "created_at": 1}))
    now = _now()
    for row in existing:
        dt = _parse_iso(row.get("created_at"))
        if dt is not None and (now - dt).total_seconds() < config.PILOT_MIN_INTERVAL_SECONDS:
            return False

    schema = load_crs_schema(schema_path)
    doc: dict[str, Any] = {"pseudo_id": pseudo_id}
    for feat in schema["features"]:
        name = feat["name"]
        doc[name] = raw_schema_values.get(name)
    doc["panel_pass"] = None
    doc["created_at"] = now.isoformat()
    db["crs_training_rows"].insert_one(doc)
    return True


def recompute_and_store(
    user_id: str,
    db: Any | None = None,
    model_path: Path | None = None,
    features_path: Path | None = None,
    results_path: Path | None = None,
    schema_path: Path | None = None,
) -> dict[str, Any]:
    db = db if db is not None else get_db()
    res = compute_crs(
        user_id,
        db,
        model_path=model_path,
        features_path=features_path,
        results_path=results_path,
        schema_path=schema_path,
    )
    if db is None:
        return res

    now = _now()
    now_iso = now.isoformat()

    # Update users.latest_scores.crs
    user_filter = {"id": user_id}
    if not db["users"].find_one(user_filter, {"_id": 0, "id": 1}):
        user_filter = {"user_id": user_id}
    db["users"].update_one(
        user_filter,
        {
            "$set": {
                "latest_scores.crs": {
                    "crs": res["crs"],
                    "mode": res["mode"],
                    "band": res["band"],
                    "at": now_iso,
                }
            }
        },
    )

    # Store crs_history snapshot (max 1 per hour)
    if res["crs"] is not None:
        snapshots = list(db["crs_history"].find({"user_id": user_id}, {"_id": 0}))
        snapshots.sort(key=lambda d: str(d.get("created_at") or ""), reverse=True)
        latest_snap = snapshots[0] if snapshots else None
        latest_dt = _parse_iso(latest_snap.get("created_at")) if latest_snap else None
        features_snap = {k: res["features"][k]["value"] for k in config.CORE_FEATURES}
        if latest_dt is None or (now - latest_dt).total_seconds() >= config.HISTORY_MIN_INTERVAL_SECONDS:
            db["crs_history"].insert_one(
                {
                    "user_id": user_id,
                    "crs": res["crs"],
                    "mode": res["mode"],
                    "features_snapshot": features_snap,
                    "confidence": res["confidence"],
                    "created_at": now_iso,
                }
            )
        else:
            db["crs_history"].update_one(
                {"user_id": user_id, "created_at": latest_snap["created_at"]},
                {
                    "$set": {
                        "crs": res["crs"],
                        "mode": res["mode"],
                        "features_snapshot": features_snap,
                        "confidence": res["confidence"],
                    }
                },
            )
        res["history"] = get_history(user_id, db, limit=20)

    _, raw_schema_values, profile = extract_features(user_id, db)
    _maybe_store_pilot_row(user_id, db, profile, res["features"], raw_schema_values, schema_path=schema_path)
    return res


def get_methodology() -> dict[str, Any]:
    baseline_rows: list[dict[str, Any]] = []
    if config.BASELINE_RESULTS_PATH.exists():
        with config.BASELINE_RESULTS_PATH.open("r", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                baseline_rows.append(
                    {
                        "model": row.get("model"),
                        "cv_acc_mean": float(row["cv_acc_mean"]) if row.get("cv_acc_mean") else None,
                        "cv_f1_mean": float(row["cv_f1_mean"]) if row.get("cv_f1_mean") else None,
                        "cv_auc_mean": float(row["cv_auc_mean"]) if row.get("cv_auc_mean") else None,
                        "holdout_acc": float(row["holdout_acc"]) if row.get("holdout_acc") else None,
                        "holdout_f1": float(row["holdout_f1"]) if row.get("holdout_f1") else None,
                        "holdout_auc": float(row["holdout_auc"]) if row.get("holdout_auc") else None,
                    }
                )

    return {
        "provisional_formula": {
            "description": (
                "Equal-weight readiness average across available core signals: "
                "Resume ATS, Interview Answers, Interview Composure, Skill Readiness, and Academics."
            ),
            "weights": config.PROVISIONAL_WEIGHTS,
            "min_core_features": config.MIN_CORE_FEATURES,
            "bands": [
                {"min": 80, "label": "Interview ready"},
                {"min": 60, "label": "Getting ready"},
                {"min": 40, "label": "Building"},
                {"min": 0, "label": "Early stage"},
            ],
        },
        "trained_model": {
            "description": (
                "Scikit-learn pipeline (Median Imputer + StandardScaler + Logistic Regression) "
                "trained on anonymized pilot sessions with faculty/T&P mock-panel readiness ratings."
            ),
            "schema_version": load_crs_schema().get("version", "1.0"),
        },
        "baseline_benchmark": {
            "note": (
                "Trained only as an academic benchmark on the 215-row Kaggle Campus Recruitment (MBA) dataset. "
                "Never used for student-facing readiness scores."
            ),
            "rows": baseline_rows,
        },
        "limitations": [
            "CRS measures interview and placement readiness, not a guarantee or probability of being hired.",
            "Provisional weights (0.2 each) are heuristic until 60-100+ pilot sessions train the multimodal model.",
            "Protected or identity attributes (gender, caste, religion, college name) are never used.",
            "Composure is an advisory heuristic from webcam facial expressions and is excluded in audio/text-only sessions.",
        ],
    }


def set_pilot_consent(user_id: str, contribute: bool, db: Any | None = None) -> dict[str, Any]:
    db = db if db is not None else get_db()
    if db is not None:
        db["profiles"].update_one(
            {"user_id": user_id},
            {"$set": {"pilot_consent": bool(contribute), "pilot_consent_updated_at": _now_iso()}},
            upsert=True,
        )
    return {"pilot_consent": bool(contribute)}


def delete_pilot_data(user_id: str, db: Any | None = None) -> dict[str, int]:
    db = db if db is not None else get_db()
    if db is None:
        return {"deleted": 0}
    pseudo_id = compute_pseudo_id(user_id)
    if hasattr(db["crs_training_rows"], "delete_many"):
        res = db["crs_training_rows"].delete_many({"pseudo_id": pseudo_id})
        deleted = getattr(res, "deleted_count", 0)
    else:
        before = db["crs_training_rows"].count_documents({"pseudo_id": pseudo_id})
        while db["crs_training_rows"].find_one({"pseudo_id": pseudo_id}):
            db["crs_training_rows"].delete_one({"pseudo_id": pseudo_id})
        deleted = before
    return {"deleted": int(deleted)}

"""Unit and API tests for Module 5 (Candidate Readiness Score)."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from modules.crs import config as crs_config
from modules.crs import routes as crs_routes
from modules.crs import service as crs_service
from scripts.build_training_csv import build_training_csv
from scripts.export_pilot_rows import export_rows
from scripts.import_panel_labels import import_labels_from_csv
from tests.test_smoke import FakeDB


@pytest.fixture
def fake_db():
    db = FakeDB()
    crs_routes._RECOMPUTE_CALLS.clear()
    crs_service._MODEL_CACHE.update({"path": None, "mtime": None, "pipeline": None, "model_info": None, "error": None})
    return db


@pytest.fixture
def client(fake_db):
    app = create_app({"TESTING": True, "JWT_SECRET_KEY": "test-crs-secret-key-min-32-bytes!", "TEST_DB": fake_db})
    return app.test_client()


def _register(client, email="crs_user@example.com"):
    res = client.post(
        "/api/auth/register",
        json={"name": "CRS Student", "email": email, "password": "Password123!"},
    )
    assert res.status_code == 201
    data = res.get_json()
    return data["user"]["id"], {"Authorization": f"Bearer {data['token']}"}


def test_provisional_crs_bounds_and_monotonicity(fake_db):
    uid_low = "u-low"
    uid_high = "u-high"
    now_iso = datetime.now(timezone.utc).isoformat()

    fake_db["users"].insert_one(
        {
            "id": uid_low,
            "latest_scores": {
                "ats": {"score": 30, "at": now_iso},
                "interview": {"answer_quality": 35, "composure": 40, "at": now_iso},
                "skillgap": {"gap_ratio": 0.7, "at": now_iso},
            },
        }
    )
    fake_db["profiles"].insert_one({"user_id": uid_low, "cgpa": 6.0, "backlogs": 2, "internships": 0, "updated_at": now_iso})

    fake_db["users"].insert_one(
        {
            "id": uid_high,
            "latest_scores": {
                "ats": {"score": 88, "at": now_iso},
                "interview": {"answer_quality": 85, "composure": 90, "at": now_iso},
                "skillgap": {"gap_ratio": 0.15, "at": now_iso},
            },
        }
    )
    fake_db["profiles"].insert_one({"user_id": uid_high, "cgpa": 9.1, "backlogs": 0, "internships": 2, "updated_at": now_iso})

    low_res = crs_service.compute_crs(uid_low, fake_db)
    high_res = crs_service.compute_crs(uid_high, fake_db)

    assert low_res["mode"] == "provisional"
    assert high_res["mode"] == "provisional"
    assert 0 <= low_res["crs"] <= 100
    assert 0 <= high_res["crs"] <= 100
    assert high_res["crs"] > low_res["crs"]
    assert high_res["band"] == "Interview ready"
    assert low_res["band"] in {"Early stage", "Building"}


def test_crs_requires_two_core_features_and_flags_staleness(fake_db):
    uid = "u-one"
    old_iso = (datetime.now(timezone.utc) - timedelta(days=45)).isoformat()
    fake_db["users"].insert_one({"id": uid, "latest_scores": {"ats": {"score": 72, "at": old_iso}}})

    res_one = crs_service.compute_crs(uid, fake_db)
    assert res_one["crs"] is None
    assert res_one["confidence"] == "low"
    assert res_one["features"]["ats_score"]["stale"] is True
    assert len(res_one["missing_inputs"]) == 4

    # Add second feature (academics) -> now CRS unlocks
    fake_db["profiles"].insert_one({"user_id": uid, "cgpa": 8.0, "backlogs": 1, "internships": 1, "updated_at": datetime.now(timezone.utc).isoformat()})
    res_two = crs_service.compute_crs(uid, fake_db)
    assert res_two["crs"] is not None
    assert res_two["features"]["academics"]["value"] == pytest.approx(0.75, abs=1e-4)
    assert "chance of getting placed" not in res_two["explanation_text"].lower()


def test_trained_mode_loads_and_refuses_mismatch(fake_db, tmp_path):
    schema = crs_service.load_crs_schema()
    feature_names = [f["name"] for f in schema["features"]]

    rng = np.random.default_rng(42)
    X = pd.DataFrame(
        {
            "ats_score": rng.uniform(30, 95, 40),
            "answer_correctness": rng.uniform(3, 9.5, 40),
            "answer_completeness": rng.uniform(3, 9.5, 40),
            "answer_relevance": rng.uniform(3, 9.5, 40),
            "answer_clarity": rng.uniform(3, 9.5, 40),
            "composure": rng.uniform(40, 95, 40),
            "skill_gap_ratio": rng.uniform(0.05, 0.8, 40),
            "cgpa": rng.uniform(5.5, 9.8, 40),
            "internships": rng.integers(0, 4, 40),
            "backlogs": rng.integers(0, 3, 40),
            "coding_solved": rng.integers(10, 400, 40),
        }
    )[feature_names]
    y = (X["ats_score"] + X["cgpa"] * 5 > 95).astype(int)

    pipe = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler()), ("model", LogisticRegression(max_iter=500))])
    pipe.fit(X, y)

    model_path = tmp_path / "crs_multimodal.joblib"
    results_path = tmp_path / "crs_multimodal_results.csv"
    joblib.dump(pipe, model_path)
    results_path.write_text("model,accuracy_mean,f1_mean,roc_auc_mean,trained_on_rows\nLogisticRegression,0.85,0.86,0.91,40\n", encoding="utf-8")

    uid = "u-trained"
    now_iso = datetime.now(timezone.utc).isoformat()
    fake_db["users"].insert_one(
        {
            "id": uid,
            "latest_scores": {
                "ats": {"score": 82, "at": now_iso},
                "interview": {
                    "answer_quality": 80,
                    "dimension_means": {"correctness": 8.2, "completeness": 7.8, "relevance": 8.5, "clarity": 7.5},
                    "composure": 84,
                    "at": now_iso,
                },
                "skillgap": {"gap_ratio": 0.2, "at": now_iso},
            },
        }
    )
    fake_db["profiles"].insert_one({"user_id": uid, "cgpa": 8.6, "backlogs": 0, "internships": 1, "updated_at": now_iso})

    res = crs_service.compute_crs(uid, fake_db, model_path=model_path, results_path=results_path)
    assert res["mode"] == "trained"
    assert 0 <= res["crs"] <= 100
    assert res["model_info"]["cv_auc"] == 0.91
    assert len(res["contributions"]) == 5

    # Missing required feature -> falls back to provisional
    fake_db["users"].update_one({"id": uid}, {"$set": {"latest_scores.interview.composure": None}})
    # Wait: FakeCollection $set only updates top-level keys, so replace latest_scores
    fake_db["users"].update_one(
        {"id": uid},
        {
            "$set": {
                "latest_scores": {
                    "ats": {"score": 82, "at": now_iso},
                    "interview": {"answer_quality": 80, "composure": None, "at": now_iso},
                    "skillgap": {"gap_ratio": 0.2, "at": now_iso},
                }
            }
        },
    )
    fallback_res = crs_service.compute_crs(uid, fake_db, model_path=model_path, results_path=results_path)
    assert fallback_res["mode"] == "provisional"
    assert fallback_res["fallback_reason"] == "missing_required_features"

    # Mismatched model features -> refuse to load and fall back
    bad_features_path = tmp_path / "bad_features.json"
    bad_features_path.write_text(json.dumps(["wrong_col_1", "wrong_col_2"]), encoding="utf-8")
    crs_service._MODEL_CACHE.update({"path": None, "mtime": None, "pipeline": None, "model_info": None, "error": None})
    mismatch_res = crs_service.compute_crs(uid, fake_db, model_path=model_path, features_path=bad_features_path, results_path=results_path)
    assert mismatch_res["mode"] == "provisional"
    assert "mismatch" in mismatch_res["fallback_reason"].lower()


def test_history_hour_cap_pilot_consent_privacy_and_roundtrip(client, fake_db, tmp_path):
    uid, headers = _register(client, "pilot1@example.com")
    uid2, headers2 = _register(client, "pilot2@example.com")
    now_iso = datetime.now(timezone.utc).isoformat()

    # Seed 4 core features for uid
    fake_db["users"].update_one(
        {"id": uid},
        {
            "$set": {
                "latest_scores": {
                    "ats": {"score": 78, "at": now_iso},
                    "interview": {
                        "answer_quality": 76,
                        "dimension_means": {"correctness": 7.5, "completeness": 7.5, "relevance": 8.0, "clarity": 7.4},
                        "composure": 82,
                        "at": now_iso,
                    },
                    "skillgap": {"gap_ratio": 0.25, "at": now_iso},
                }
            }
        },
    )
    fake_db["profiles"].insert_one({"user_id": uid, "cgpa": 8.2, "backlogs": 0, "internships": 1, "updated_at": now_iso})

    # Recompute twice within 1 hour -> only 1 history row, no pilot row yet (consent off)
    r1 = client.post("/api/crs/recompute", headers=headers)
    assert r1.status_code == 200
    r2 = client.post("/api/crs/recompute", headers=headers)
    assert r2.status_code == 200
    assert fake_db["crs_history"].count_documents({"user_id": uid}) == 1
    assert fake_db["crs_training_rows"].count_documents({}) == 0

    # Opt-in pilot consent -> recompute twice -> max 1 pilot row per day, no PII
    c_res = client.put("/api/crs/pilot-consent", headers=headers, json={"contribute": True})
    assert c_res.status_code == 200
    assert c_res.get_json()["pilot_consent"] is True

    client.post("/api/crs/recompute", headers=headers)
    client.post("/api/crs/recompute", headers=headers)
    assert fake_db["crs_training_rows"].count_documents({}) == 1

    row = fake_db["crs_training_rows"].docs[0]
    for pii_key in ("user_id", "email", "name", "roll_no"):
        assert pii_key not in row
    assert row["pseudo_id"] != uid
    assert row["panel_pass"] is None

    # Export -> fill label -> import -> build training CSV round-trip
    export_csv = tmp_path / "pilot_export.csv"
    exported = export_rows(fake_db["crs_training_rows"].docs, export_csv)
    assert exported == 1

    df = pd.read_csv(export_csv)
    df["panel_pass"] = 1
    df.to_csv(export_csv, index=False)

    stats = import_labels_from_csv(export_csv, fake_db)
    assert stats["updated"] == 1
    assert fake_db["crs_training_rows"].docs[0]["panel_pass"] == 1

    train_csv = tmp_path / "train.csv"
    n_train = build_training_csv(fake_db["crs_training_rows"].docs, train_csv)
    assert n_train == 1

    # User 2 cannot delete User 1's pilot row; User 1 can delete their own
    del2 = client.delete("/api/crs/pilot-data", headers=headers2)
    assert del2.status_code == 200
    assert del2.get_json()["deleted"] == 0
    assert fake_db["crs_training_rows"].count_documents({}) == 1

    del1 = client.delete("/api/crs/pilot-data", headers=headers)
    assert del1.status_code == 200
    assert del1.get_json()["deleted"] == 1
    assert fake_db["crs_training_rows"].count_documents({}) == 0


def test_methodology_auth_and_rate_limit(client):
    assert client.get("/api/crs").status_code == 401

    _, headers = _register(client, "rate@example.com")
    meth = client.get("/api/crs/methodology", headers=headers)
    assert meth.status_code == 200
    mdata = meth.get_json()
    assert len(mdata["baseline_benchmark"]["rows"]) >= 4

    for _ in range(crs_config.RECOMPUTE_RATE_LIMIT_PER_MIN):
        assert client.post("/api/crs/recompute", headers=headers).status_code == 200
    assert client.post("/api/crs/recompute", headers=headers).status_code == 429

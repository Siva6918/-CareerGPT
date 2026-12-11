"""Train multimodal CRS model from real pilot data (CSV or MongoDB)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RepeatedStratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from xgboost import XGBClassifier

SEED = 42


def load_data(csv_path: str | None, use_mongo: bool) -> pd.DataFrame:
    if csv_path:
        return pd.read_csv(csv_path, comment="#")
    if use_mongo:
        import os
        import certifi
        from dotenv import load_dotenv
        from pymongo import MongoClient

        load_dotenv(Path(__file__).resolve().parents[1] / "backend" / ".env")
        uri = os.getenv("MONGODB_URI", "").strip()
        if not uri:
            raise RuntimeError("MONGODB_URI missing in backend/.env")
        client = MongoClient(uri, tlsCAFile=certifi.where(), serverSelectionTimeoutMS=10000)
        db = client.get_default_database() or client["careergpt"]
        rows = list(db["crs_training_rows"].find({}, {"_id": 0}))
        client.close()
        return pd.DataFrame(rows)
    raise ValueError("Provide --csv or --mongo")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=str, default=None)
    parser.add_argument("--mongo", action="store_true")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    schema = json.loads((Path(__file__).resolve().parent / "crs_schema.json").read_text(encoding="utf-8"))
    feature_names = [f["name"] for f in schema["features"]]
    target = schema["label"]

    df = load_data(args.csv, args.mongo)
    X = df[feature_names]
    y = df[target].astype(int)

    models = {
        "LogisticRegression": LogisticRegression(C=1.0, max_iter=1000, random_state=SEED),
        "RandomForest": RandomForestClassifier(n_estimators=200, random_state=SEED),
        "XGBoost": XGBClassifier(n_estimators=100, max_depth=3, eval_metric="logloss", random_state=SEED),
        "SVM_RBF": SVC(kernel="rbf", probability=True, random_state=SEED),
    }

    n_splits = min(5, int(y.value_counts().min()))
    cv = RepeatedStratifiedKFold(n_splits=max(2, n_splits), n_repeats=3, random_state=SEED)

    rows = []
    best_pipe = None
    best_auc = -1.0
    for name, est in models.items():
        pipe = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler()), ("model", est)])
        res = cross_validate(pipe, X, y, cv=cv, scoring=["accuracy", "f1", "roc_auc"])
        auc_mean = float(np.mean(res["test_roc_auc"]))
        rows.append(
            {
                "model": name,
                "accuracy_mean": round(float(np.mean(res["test_accuracy"])), 4),
                "f1_mean": round(float(np.mean(res["test_f1"])), 4),
                "roc_auc_mean": round(auc_mean, 4),
            }
        )
        if auc_mean > best_auc:
            best_auc = auc_mean
            best_pipe = pipe

    # Fit Logistic Regression pipeline for explainability + save best model
    lr_pipe = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler()), ("model", models["LogisticRegression"])])
    lr_pipe.fit(X, y)
    X_scaled = lr_pipe[:-1].transform(X)
    _ = shap.LinearExplainer(lr_pipe.named_steps["model"], X_scaled).shap_values(X_scaled)

    best_pipe.fit(X, y)
    models_dir = repo_root / "resources" / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(best_pipe, models_dir / "crs_multimodal.joblib")

    results_dir = repo_root / "docs" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(results_dir / "crs_multimodal_results.csv", index=False)
    print("Saved crs_multimodal.joblib and crs_multimodal_results.csv")


if __name__ == "__main__":
    main()

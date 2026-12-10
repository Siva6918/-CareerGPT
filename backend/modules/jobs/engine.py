"""Lazy singleton for the FAISS job index + metadata, sharing the MiniLM model."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import faiss
import numpy as np
import pandas as pd

from modules.skills.mapper import get_display_name, get_skills_mapper, resolve_models_dir

_JOBS_LOCK = threading.Lock()
_JOBS_SINGLETON: JobsIndex | None = None


class JobsIndex:
    """Thread-safe holder for jobs.faiss, jobs_meta.parquet, and embedding_config.json."""

    def __init__(self, models_dir: str | Path | None = None) -> None:
        mdir = resolve_models_dir(models_dir)
        faiss_path = mdir / "jobs.faiss"
        meta_path = mdir / "jobs_meta.parquet"
        cfg_path = mdir / "embedding_config.json"

        for p in (faiss_path, meta_path, cfg_path):
            if not p.exists():
                raise RuntimeError(f"Missing required job index asset: {p}")

        self.config: dict[str, Any] = json.loads(cfg_path.read_text(encoding="utf-8"))
        self.index = faiss.read_index(str(faiss_path))
        self.meta = pd.read_parquet(meta_path).reset_index(drop=True)

        expected_dim = int(self.config.get("dimension", 384))
        if self.index.ntotal != len(self.meta):
            raise RuntimeError(
                f"Job index mismatch: jobs.faiss has {self.index.ntotal} vectors "
                f"but jobs_meta.parquet has {len(self.meta)} rows."
            )
        if self.index.d != expected_dim:
            raise RuntimeError(
                f"Job index dimension mismatch: jobs.faiss d={self.index.d} "
                f"!= embedding_config.json dimension={expected_dim}."
            )
        if not bool(self.config.get("normalize_embeddings", False)):
            raise RuntimeError("embedding_config.json must have normalize_embeddings=true for cosine IP search.")

        # Reuse the exact same MiniLM model singleton from SkillsMapper
        self.mapper = get_skills_mapper(mdir)
        model = self.mapper._get_model()
        max_seq = int(self.config.get("max_seq_length", 256))
        if hasattr(model, "max_seq_length") and int(model.max_seq_length) != max_seq:
            model.max_seq_length = max_seq

        self.meta["job_id"] = self.meta["job_id"].astype(str)
        self.id_to_idx: dict[str, int] = {
            jid: idx for idx, jid in enumerate(self.meta["job_id"].tolist())
        }
        self._records: list[dict[str, Any]] = self.meta.to_dict(orient="records")

        skills_path = mdir / "jobs_skills.parquet"
        if not skills_path.exists():
            raise RuntimeError(
                f"Missing precomputed job skills file: {skills_path}. Run scripts/precompute_job_skills.py."
            )
        skills_df = pd.read_parquet(skills_path)
        skills_df["job_id"] = skills_df["job_id"].astype(str)
        skill_map: dict[str, list[str]] = {
            jid: list(sk) for jid, sk in zip(skills_df["job_id"].tolist(), skills_df["skills"].tolist())
        }
        self._precomputed_skills: list[list[str]] = [
            skill_map.get(str(rec["job_id"]), []) for rec in self._records
        ]

    def warm_up(self) -> None:
        self.mapper.warm_up()

    def search_vectors(self, query_text: str, top_k: int = 100) -> tuple[np.ndarray, np.ndarray]:
        vec = self.mapper.encode_texts([query_text]).astype("float32")
        norms = np.linalg.norm(vec, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        vec = vec / norms
        k = min(int(top_k), self.index.ntotal)
        scores, indices = self.index.search(vec, k)
        return scores[0], indices[0]

    def get_record(self, idx: int) -> dict[str, Any]:
        return self._records[idx]

    def get_by_job_id(self, job_id: str) -> dict[str, Any] | None:
        idx = self.id_to_idx.get(str(job_id))
        if idx is None:
            return None
        return self._records[idx]

    def extract_job_skills(self, idx: int) -> list[str]:
        """Return precomputed canonical tech skills for row index (no per-request extraction)."""
        return self._precomputed_skills[idx]

    def get_facets(self) -> dict[str, Any]:
        exp_vals = sorted(
            {str(v).strip() for v in self.meta["experience_level"].dropna().tolist() if str(v).strip()}
        )
        wt_vals = sorted(
            {str(v).strip() for v in self.meta["work_type"].dropna().tolist() if str(v).strip()}
        )
        return {
            "experience_levels": exp_vals,
            "work_types": wt_vals,
            "has_posted_date": "posted" in self.meta.columns,
            "has_remote_flag": True,
        }


def get_jobs_index(models_dir: str | Path | None = None) -> JobsIndex:
    global _JOBS_SINGLETON
    if _JOBS_SINGLETON is None:
        with _JOBS_LOCK:
            if _JOBS_SINGLETON is None:
                _JOBS_SINGLETON = JobsIndex(models_dir)
    return _JOBS_SINGLETON

"""Singleton O*NET skills mapper and MiniLM encoder for backend modules."""

from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Any

import faiss
import numpy as np


class SkillsMapper:
    """Maps resume/JD skill strings to canonical O*NET skill names."""

    def __init__(
        self,
        vocab_path: Path,
        faiss_path: Path,
        meta_path: Path,
    ) -> None:
        with open(vocab_path, "r", encoding="utf-8") as f:
            self.vocab: list[dict[str, Any]] = json.load(f)

        self.alias_to_canonical: dict[str, str] = {}
        for item in self.vocab:
            canon = item["canonical"]
            self.alias_to_canonical[canon.lower()] = canon
            for alias in item.get("aliases", []):
                self.alias_to_canonical[alias.lower()] = canon

        sorted_aliases = sorted(self.alias_to_canonical.keys(), key=len, reverse=True)
        self._patterns: list[tuple[re.Pattern[str], str]] = []
        for alias in sorted_aliases:
            if len(alias) < 2 and alias not in {"c", "r"}:
                continue
            esc = re.escape(alias)
            pat = re.compile(rf"(?<![A-Za-z0-9_]){esc}(?![A-Za-z0-9_])", re.IGNORECASE)
            self._patterns.append((pat, self.alias_to_canonical[alias]))

        self.index = faiss.read_index(str(faiss_path)) if faiss_path.exists() else None
        self.meta: list[str] = (
            json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else []
        )
        self._model = None

    def _get_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        return self._model

    def warm_up(self) -> None:
        """Load MiniLM model into memory and run a tiny warmup encode."""
        model = self._get_model()
        _ = model.encode(["python"], normalize_embeddings=True, convert_to_numpy=True)

    def encode_texts(self, texts: list[str]) -> np.ndarray:
        """Encode a list of texts into L2-normalized float32 embeddings."""
        if not texts:
            return np.zeros((0, 384), dtype=np.float32)
        model = self._get_model()
        return model.encode(
            texts,
            batch_size=32,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        ).astype("float32")

    def extract_skills(self, text: str) -> list[str]:
        """Extract deduplicated canonical skills from text using word-boundary rules."""
        if not text:
            return []
        found: list[str] = []
        seen: set[str] = set()
        for pat, canon in self._patterns:
            if pat.search(text) and canon not in seen:
                seen.add(canon)
                found.append(canon)
        return found

    def map_skill(self, text: str, threshold: float = 0.60) -> tuple[str, float]:
        """Map a single skill string via exact alias match, then FAISS MiniLM."""
        cleaned = re.sub(r"\s+", " ", (text or "").strip().lower())
        if not cleaned:
            return ("unmapped", 0.0)
        if cleaned in self.alias_to_canonical:
            return (self.alias_to_canonical[cleaned], 1.0)

        compact = cleaned.replace(" ", "").replace("-", "").replace(".", "")
        for alias, canon in self.alias_to_canonical.items():
            if alias.replace(" ", "").replace("-", "").replace(".", "") == compact:
                return (canon, 0.98)

        if self.index is None or not self.meta:
            return ("unmapped", 0.0)

        vec = self.encode_texts([cleaned])
        scores, idxs = self.index.search(vec, 1)
        best_score = float(scores[0][0])
        best_idx = int(idxs[0][0])
        if best_score >= threshold and 0 <= best_idx < len(self.meta):
            return (self.meta[best_idx], round(best_score, 4))
        return ("unmapped", round(best_score, 4))


_LOCK = threading.Lock()
_SINGLETON: SkillsMapper | None = None
_ROLE_REQS: dict[str, Any] | None = None


def resolve_models_dir(models_dir: str | Path | None = None) -> Path:
    if models_dir:
        p = Path(models_dir)
        if p.is_absolute():
            return p
        return (Path(__file__).resolve().parents[2] / p).resolve()
    return (Path(__file__).resolve().parents[3] / "resources" / "models").resolve()


def get_skills_mapper(models_dir: str | Path | None = None) -> SkillsMapper:
    """Return lazy singleton SkillsMapper instance."""
    global _SINGLETON
    if _SINGLETON is not None:
        return _SINGLETON
    with _LOCK:
        if _SINGLETON is None:
            mdir = resolve_models_dir(models_dir)
            _SINGLETON = SkillsMapper(
                vocab_path=mdir / "skills_vocab.json",
                faiss_path=mdir / "skills.faiss",
                meta_path=mdir / "skills_meta.json",
            )
    return _SINGLETON


def get_role_requirements(models_dir: str | Path | None = None) -> dict[str, Any]:
    """Load cached role_requirements.json mapping SOC codes to required skills."""
    global _ROLE_REQS
    if _ROLE_REQS is not None:
        return _ROLE_REQS
    with _LOCK:
        if _ROLE_REQS is None:
            path = resolve_models_dir(models_dir) / "role_requirements.json"
            _ROLE_REQS = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return _ROLE_REQS

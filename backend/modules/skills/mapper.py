"""Singleton O*NET skills mapper and MiniLM encoder for backend modules."""

from __future__ import annotations

import json
import os
import re
import threading
from pathlib import Path
from typing import Any

os.environ.setdefault("USE_TF", "0")

import faiss
import numpy as np

# Generic single words that must NOT be matched as standalone skills
GENERIC_SINGLE_WORD_STOPLIST = {
    "science", "monitoring", "management", "communication", "writing", "reading",
    "speaking", "learning", "design", "analysis", "systems", "software",
    "technology", "data", "engineering", "development", "support", "testing",
    "security", "operations", "service", "business", "research", "marketing",
    "sales", "project", "planning", "training", "english", "mathematics",
    "administration", "network", "networks", "database", "databases", "web",
    "cloud", "mobile", "application", "applications", "programming", "computer",
    "computers", "information", "analytics", "automation", "architecture",
    "quality", "assurance", "control", "process", "processes", "tool", "tools",
    "platform", "framework", "language", "languages", "code", "coding",
    "report", "reporting", "document", "documentation", "team", "work",
    "office", "word", "excel", "access", "power", "studio", "server",
    "client", "portal", "stack", "full", "front", "back", "end",
}

EXACT_TECH_SINGLE_WORDS = {
    "c", "r", "go", "sql", "git", "html", "css", "aws", "java", "bash",
    "linux", "react", "flask", "django", "docker", "python", "mongodb",
    "mysql", "postgresql", "redis", "rust", "scala", "ruby", "php",
    "swift", "kotlin", "perl", "sas", "matlab", "kubernetes", "typescript",
    "javascript", "angular", "vue", "svelte", "fastapi", "pytorch",
    "tensorflow", "keras", "pandas", "numpy", "spark", "hadoop", "kafka",
    "airflow", "jenkins", "terraform", "ansible", "graphql", "tailwind",
    "bootstrap", "jquery", "ajax", "selenium", "cypress", "playwright",
    "pytest", "jest", "figma", "jira", "slack", "bitbucket", "github",
    "gitlab", "splunk", "tableau", "powerbi",
}

DISPLAY_NAME_OVERRIDES = {
    "cascading style sheets css": "CSS",
    "css": "CSS",
    "amazon web services": "AWS",
    "aws": "AWS",
    "amazon web services aws software": "AWS",
    "amazon web services aws cloudformation": "AWS CloudFormation",
    "amazon elastic compute cloud ec2": "AWS EC2",
    "amazon dynamodb": "DynamoDB",
    "amazon redshift": "Redshift",
    "apple ios": "iOS",
    "ios": "iOS",
    "apple macos": "macOS",
    "google android": "Android",
    "atlassian bitbucket": "Bitbucket",
    "bitbucket": "Bitbucket",
    "atlassian confluence": "Confluence",
    "atlassian jira": "Jira",
    "oracle java": "Java",
    "oracle pl/sql": "PL/SQL",
    "microsoft sql server": "SQL Server",
    "microsoft azure": "Azure",
    "microsoft visual studio": "Visual Studio",
    "apache subversion svn": "SVN",
    "apache kafka": "Kafka",
    "apache spark": "Spark",
    "apache hadoop": "Hadoop",
    "apache airflow": "Airflow",
    "apache maven": "Maven",
    "apache tomcat": "Tomcat",
    "apache cassandra": "Cassandra",
    "apache hive": "Hive",
    "ansible software": "Ansible",
    "alteryx software": "Alteryx",
    "adobe creative cloud software": "Adobe Creative Cloud",
    "structured query language sql": "SQL",
    "node.js": "Node.js",
    "express.js": "Express.js",
    "react": "React",
    "rest api": "REST API",
}


def get_display_name(canonical: str) -> str:
    """Return clean UI display name for a canonical skill."""
    low = (canonical or "").strip().lower()
    if low in DISPLAY_NAME_OVERRIDES:
        return DISPLAY_NAME_OVERRIDES[low]
    return canonical.strip()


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
            if self._is_stoplisted(canon):
                continue
            self.alias_to_canonical[canon.lower()] = canon
            for alias in item.get("aliases", []):
                a_low = alias.lower().strip()
                if not self._is_stoplisted(a_low):
                    self.alias_to_canonical[a_low] = canon

        # Ensure essential developer technologies are always extractable
        extra_tech_aliases = {
            "express": "Express.js",
            "expressjs": "Express.js",
            "express.js": "Express.js",
            "tailwind": "CSS",
            "tailwindcss": "CSS",
            "tailwind css": "CSS",
            "css": "CSS",
            "aws": "Amazon Web Services",
            "next.js": "Next.js",
            "nextjs": "Next.js",
            "fastapi": "FastAPI",
            "ci/cd": "CI/CD",
            "cicd": "CI/CD",
            "jest": "Jest",
            "pytest": "Pytest",
            "selenium": "Selenium",
            "cypress": "Cypress",
            "playwright": "Playwright",
            "pandas": "Pandas",
            "numpy": "NumPy",
            "scikit-learn": "Machine Learning",
            "sklearn": "Machine Learning",
            "power bi": "Power BI",
            "powerbi": "Power BI",
            "tableau": "Tableau",
            "redis": "Redis",
            "graphql": "GraphQL",
            "terraform": "Terraform",
            "jenkins": "Jenkins",
            "kotlin": "Kotlin",
            "swift": "Swift",
            "go": "Go",
            "golang": "Go",
            "rust": "Rust",
        }
        for alias, canon in extra_tech_aliases.items():
            self.alias_to_canonical.setdefault(alias, canon)

        sorted_aliases = sorted(self.alias_to_canonical.keys(), key=len, reverse=True)
        self._patterns: list[tuple[re.Pattern[str], str]] = []
        for alias in sorted_aliases:
            if len(alias) < 2 and alias not in {"c", "r"}:
                continue
            if self._is_stoplisted(alias):
                continue
            esc = re.escape(alias)
            pat = re.compile(rf"(?<![A-Za-z0-9_]){esc}(?![A-Za-z0-9_])", re.IGNORECASE)
            self._patterns.append((pat, self.alias_to_canonical[alias]))

        self.index = faiss.read_index(str(faiss_path)) if faiss_path.exists() else None
        self.meta: list[str] = (
            json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else []
        )
        self._model = None

    @staticmethod
    def _is_stoplisted(term: str) -> bool:
        low = (term or "").strip().lower()
        if not low:
            return True
        if " " not in low and low in GENERIC_SINGLE_WORD_STOPLIST and low not in EXACT_TECH_SINGLE_WORDS:
            return True
        return False

    def _get_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        return self._model

    def warm_up(self) -> None:
        model = self._get_model()
        _ = model.encode(["python"], normalize_embeddings=True, convert_to_numpy=True)

    def encode_texts(self, texts: list[str]) -> np.ndarray:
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
            if pat.search(text):
                disp_key = get_display_name(canon).lower()
                if disp_key not in seen:
                    seen.add(disp_key)
                    found.append(canon)
        return found

    def map_skill(self, text: str, threshold: float = 0.60) -> tuple[str, float]:
        cleaned = re.sub(r"\s+", " ", (text or "").strip().lower())
        if not cleaned or self._is_stoplisted(cleaned):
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
            cand = self.meta[best_idx]
            if not self._is_stoplisted(cand):
                return (cand, round(best_score, 4))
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
    global _ROLE_REQS
    if _ROLE_REQS is not None:
        return _ROLE_REQS
    with _LOCK:
        if _ROLE_REQS is None:
            path = resolve_models_dir(models_dir) / "role_requirements.json"
            _ROLE_REQS = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return _ROLE_REQS

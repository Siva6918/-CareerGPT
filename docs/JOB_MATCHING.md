# CareerGPT — Module 4 Job Matching Specification

> **Disclaimer:** `match_pct` is a **heuristic ranking score** designed to order sample job postings by relevance to a student's skills and projects. It is **not** a probability of being shortlisted or hired.

## 1. Retrieval & Hybrid Ranking (`backend/modules/jobs/config.py`)

1. **Privacy-Safe Query Construction**:
   - Never includes name, email, or phone number.
   - Format: `"{target_title}. Skills: {top 25 skills}. {first ~150 words of Projects or Summary}"`
   - Skills combine confirmed portfolio skills + resume-extracted skills, prioritizing skills required by the student's target Career Track.
2. **Dense Vector Retrieval (FAISS)**:
   - Reuses the shared `sentence-transformers/all-MiniLM-L6-v2` singleton (`normalize_embeddings=True`, `max_seq_length=256`, `384-d`).
   - Searches `resources/models/jobs.faiss` (`IndexFlatIP`, `7,376` IT/software postings) for the top `100` candidates.
3. **Filters & Fresher Preference**:
   - Optional filters: `experience`, `work_type`, `remote` (matched on location/title), `location_query`.
   - `fresher_friendly` flag is `true` for `Internship`, `Entry level`, `Associate`, or titles containing `intern`, `junior`, `trainee`, `fresher`, `graduate`, or `associate`, used as a tie-breaker on equal `match_pct`.
4. **Hybrid Score (`0–100`)**:
   $$\text{match\_pct} = \text{round}\big(0.60 \cdot S_{\text{sem}} + 0.40 \cdot S_{\text{overlap}}\big)$$
   - `semantic`: Cosine similarity linearly rescaled between calibrated bounds `SEMANTIC_SIM_LOW = 0.5735` and `SEMANTIC_SIM_HIGH = 0.7311`, clipped to `[0, 100]`.
   - `skill_overlap`: Share of canonical tech skills extracted from the job title + snippet that appear in the student's skill set (`0–100`).
5. **Deduplication & Variety**:
   - Deduplicates by normalized `(company, title)` and caps at **2 jobs per company in the top 10**.

## 2. Dataset & Limitations
- **Sample Dataset**: `7,376` IT/software LinkedIn postings from a 2023–24 snapshot (mostly US).
- **Missing Metadata**: `jobs_meta.parquet` does not include a `posted` date column (`has_posted_date: false`) or a dedicated `remote` boolean column (handled via location/title text match); `skills` in the parquet contains broad LinkedIn industry labels (`Information Technology`), so canonical tech skills are extracted from `title + snippet` via the shared `SkillsMapper`.

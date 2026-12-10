# CareerGPT — Step 4.2 Report (Module 4: Job Recommender)

## 1. What Was Built
- **Shared Index Singleton (`backend/modules/jobs/engine.py`)**:
  - Loads `jobs.faiss`, `jobs_meta.parquet` (`7,376` postings), `jobs_skills.parquet` (precomputed once via `backend/scripts/precompute_job_skills.py`, removing per-request skill extraction), and `embedding_config.json` once, validating `index.ntotal == len(meta)`, `dimension == 384`, `normalize_embeddings == true`, and `max_seq_length == 256`.
  - Reuses the exact `all-MiniLM-L6-v2` model instance from `modules.skills.mapper` (no duplicate model load) and warms up at Flask startup.
- **Hybrid Retrieval & Ranking (`backend/modules/jobs/service.py`, `config.py`, `routes.py`)**:
  - Privacy-safe query builder (`target_title` + top 25 skills + ~150 words of Projects/Summary; returns `400 NO_PROFILE_DATA` when both resume and skills are missing).
  - FAISS top-100 retrieval -> optional filters (`experience`, `work_type`, `remote`, `location_query`) -> `0.60 * semantic + 0.40 * skill_overlap` -> fresher-friendly tie-break -> `(company, title)` deduplication + max 2 jobs per company in top 10.
  - Endpoints: `POST /api/jobs/recommend` (30/min rate limit, updates `users.latest_scores.jobs`), `GET /api/jobs/facets`, `GET /api/jobs/:job_id`, `GET /api/jobs/saved`, `POST /api/jobs/saved`, `DELETE /api/jobs/saved/:job_id` (unique index on `(user_id, job_id)` in `saved_jobs`).
- **Frontend (`/app/jobs` & Dashboard Card)**:
  - Header strip with match-basis chips (`Resume`, `Track`, `N skills`) and `Change` popover, live filter bar, `Recommended` / `Saved` tabs, collapsible 2023–24 sample dataset note, two-pane list + sticky detail panel (responsive full-page detail on mobile), `Why this match` breakdown, `Open posting`, `Save`, and `Close the gap` link to `/app/skillgap` with missing skills in query params.
  - Dashboard `Job Match` card now displays `user.latest_scores.jobs.top1_match` and saved jobs count.

---

## 2. Calibration, Validation & Latency (`backend/scripts/validate_jobs.py`)
- **Calibration** on half of the 300-resume Kaggle sample (`seed=42`, `150` IT vs `150` unrelated):
  - `SEMANTIC_SIM_LOW = 0.5735`, `SEMANTIC_SIM_HIGH = 0.7311` (written to `backend/modules/jobs/config.py`).
- **Held-out Separation** (`docs/results/jobs_validation.csv`):
  - Held-out mean top-1 `match_pct`: **IT `56.93`** vs **Unrelated `23.44`**.
  - Held-out **ROC-AUC**: **`top1_match_pct = 0.8406`** (`top1_semantic = 0.7781`).
- **Latency (200 recommend calls including query embedding, with precomputed `jobs_skills.parquet`)**:
  - **Median: `53.51 ms`** | **p95: `68.72 ms`** (target `< 200 ms`; warm `/api/jobs/recommend` API test measured **`28.48 ms`**).
- **Human Evaluation Sheet (`docs/results/jobs_eval_sheet.csv`)**:
  - Generated `100` rows (`20` profiles x top `5` jobs) with empty `rater1`, `rater2`, `rater3` columns. `backend/scripts/score_eval_sheet.py` is ready to compute Precision@5, nDCG@5, and average pairwise Cohen's kappa once team members fill in ratings (`0/1/2`).

---

## 3. Pytest & Build Results
- **Backend `pytest`** (`tests/test_smoke.py`, `tests/test_resume.py`, `tests/test_jobs.py`):
  - `Warm /api/jobs/recommend latency: 28.48 ms`
  - `MERN top 5 titles: ['Frontend Developer', 'Javascript Developer', 'Javascript Developer', 'Java Full stack developer at Onsite ( Full Time )', 'UI Developer (Full Time)']`
  - `Data Science top 5 titles: ['Developer', 'Python Developer with AI/ML', 'Machine Learning Engineer/Python Developer', 'Data Scientist', 'Python Developer with AI/ML Skills']`
  - Summary: `============ 13 passed, 1 skipped, 11 warnings in 66.11s (0:01:06) ============` (`test_ocr_scanned_pdf_and_blank_image` skipped because Tesseract OCR is not installed on host).
- **Frontend build**: `npm run build` passed (`vite build`, `dist/assets/index-DfGt5rC3.js 815.62 kB`).

---

## 4. Metadata Notes & Not Done
- **Missing Metadata Columns**: `jobs_meta.parquet` does not contain a `posted` date column (`has_posted_date: false`), so the `"Most recent"` sort option is hidden in the UI. It also lacks a boolean `remote` column, so `remote` filtering matches `"remote"` in `location` or `title`.
- **Human Ratings**: `jobs_eval_sheet.csv` is left unrated for the three team members to score independently; `score_eval_sheet.py` has not been run on filled ratings yet.
- **Limitations**: Static 2023–24 LinkedIn sample (mostly US postings), proxy IT-vs-unrelated separation rather than hiring outcomes, and pending human relevance evaluation.

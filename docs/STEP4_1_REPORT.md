# CareerGPT — Step 4.1 Report (Module 1: Resume ATS)

## 1. What Was Built
- **Skills Singleton (`backend/modules/skills/mapper.py`)**: Reusable O*NET skill extractor + FAISS/MiniLM mapper (`all-MiniLM-L6-v2`) warmed up once at Flask app start.
- **Resume Parser & OCR (`backend/modules/resume/parser.py`)**:
  - Magic-byte validation (`PDF`, `DOCX`, `PNG`, `JPG`), filename sanitization, encrypted-PDF rejection, 8-page limit, 20 s parse timeout.
  - PyMuPDF text extraction + `python-docx` paragraphs/tables + Tesseract OCR fallback (`300 DPI`, grayscale + auto-contrast + median denoise, `--oem 1 --psm 3` with `--psm 6` fallback, max 4 OCR pages, 60 s OCR timeout, semaphore(2)).
  - Tolerant section detection, contact signals (booleans only; phone numbers never stored), bullet/action-verb/quantified stats, and `/api/health` `"ocr": "up"|"down"`.
- **ATS Scorer & Persistence (`backend/modules/resume/scorer.py`, `service.py`, `routes.py`, `config.py`)**:
  - GridFS `resume_files` storage (owner-only), SHA-256 deduplication, 10 analyses/min rate limit, latest 20 analyses retention, `users.latest_scores.ats` update, and full cascade delete.
  - Role mode (`role_requirements.json` + `onet_roles`) and JD mode (`>= 50` words); 4-component ATS proxy + max 8 rule-based tips.
- **Frontend (`/app/resume` & Dashboard card)**:
  - Drag-and-drop upload, stored-resume Download/Replace/Delete, target role search vs JD paste, step-wise progress, glowing ATS ring + band + delta, OCR banner, 4-bar breakdown, matched/missing/extra skill chips + "Add detected skills to my profile" modal, checkable tips with copyable examples, "What the ATS sees" preview, Recharts history trend + compare, and real latest ATS score on Dashboard.

---

## 2. Installs & Environment
- Installed CPU PyTorch (`torch-2.15.0+cpu`, `126.6 MB` download) + `PyMuPDF`, `python-docx`, `pytesseract`, `Pillow`, `sentence-transformers`, `faiss-cpu`, `numpy`, `pandas`, `pyarrow`, `reportlab` in `backend/venv` (Python `3.12.4`).
- Added `MODELS_DIR=../resources/models` and `TESSERACT_CMD=` to `backend/.env.example` and `backend/.env`.
- **Tesseract OCR (Not Installed on Host)**:
  1. Download the Windows installer from UB Mannheim: https://github.com/UB-Mannheim/tesseract/wiki
  2. During install, ensure **English (`eng`)** language data is selected.
  3. Either add `C:\Program Files\Tesseract-OCR` to `PATH` or set `TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe` in `backend/.env`.

---

## 3. Validation, Timing & Endpoints
- **v1 Diagnostic (`skill_coverage` ROC-AUC `0.4872`)**: Inspecting 10 `INFORMATION-TECHNOLOGY` resumes against `15-1252.00` showed `32` required skills = `7` general O*NET soft skills (`Critical Thinking`, `Active Listening`, `Reading Comprehension`, etc.) + `25` alphabetically sliced `A*` tools (`Adobe Acrobat`, `Adobe After Effects`, ..., `Apple macOS`), yielding `0%–3.1%` coverage across IT resumes.
- **v2 Fix (`backend/modules/resume/scorer.py`, `config.py`)**:
  - Excluded general O*NET skills from `skill_coverage` and returned them separately as `soft_skills_mentioned[]`.
  - Selected up to `20` technology skills via round-robin across `CORE_TECH_CATEGORIES` with canonical alias normalization (`Oracle Java` -> `Java`, `GitHub` -> `Git`, etc.).
- **Calibration & Validation (`backend/scripts/validate_ats.py`, `docs/results/ats_validation.csv`)** on 300 Kaggle resumes (150 IT vs 150 unrelated, 50/50 split, seed `42`, unchanged weights `50/25/15/10`):
  - Calibrated semantic bounds: `SEMANTIC_SIM_LOW = 0.1695`, `SEMANTIC_SIM_HIGH = 0.3909`.
  - **v1 (`15-1252.00` Software Developers)**: IT mean `21.00` vs Unrelated `9.88` | ROC-AUC: `ats_score = 0.8736`, `skill_coverage = 0.4872`, `semantic_match = 0.8812`, `section_completeness = 0.5196`, `format_quality = 0.4352`.
  - **v2 (`15-1252.00` Software Developers)**: IT mean `21.73` vs Unrelated `9.41` | ROC-AUC: `ats_score = 0.8887`, `skill_coverage = 0.5806`, `semantic_match = 0.8812`, `section_completeness = 0.5196`, `format_quality = 0.4352`.
  - **v2 (`15-1254.00` Web Developers)**: IT mean `21.62` vs Unrelated `8.35` | ROC-AUC: `ats_score = 0.9089`, `skill_coverage = 0.6948`, `semantic_match = 0.8993`, `section_completeness = 0.5196`, `format_quality = 0.4352`.
  - *Honest note:* `skill_coverage` on Software Developers (`0.5806`) remains modest because O*NET `hot_tech` within each category is still ordered alphabetically (`Apache*`/`Amazon*` first) and Kaggle's `INFORMATION-TECHNOLOGY` category contains many IT support/admin resumes rather than software engineering resumes.
- **v3 Career Tracks, Skills Hygiene & Role Search (`feature/step4-1-tracks`)**:
  - Built `backend/modules/resume/tracks.py` + `resources/models/track_requirements.json` for 10 curated Career Tracks from `jobs_meta.parquet` + `postings.csv` (2023–24 sample, top 20 canonical skills with $\ge 8\%$ document frequency). Default target mode set to `"track"` in `config.py`.
  - **Skills Hygiene (`backend/modules/skills/mapper.py`)**: Added `DISPLAY_NAME_OVERRIDES` (`CSS`, `AWS`, `iOS`, `Bitbucket`, `Node.js`, etc.) and `GENERIC_SINGLE_WORD_STOPLIST` (`science`, `monitoring`, `management`, `communication`, etc.) so `"Computer Science"` no longer extracts `"Science"`.
  - **Role Search (`backend/modules/roles/routes.py`)**: Returns curated Career Tracks first (`kind: "track"`), then O*NET occupations (`kind: "onet"`), matching titles/aliases/alt_titles with MiniLM semantic fallback and tech-first sorting.
  - **v3 Held-out Validation (`validate_ats.py`, same 50/50 split, seed `42`, unchanged weights)**:
    - `track:full-stack` (697 postings): IT `15.52` vs Unrelated `6.63` | ROC-AUC: `ats_score = 0.8178`, `skill_coverage = 0.7414`, `semantic_match = 0.7924`.
    - `track:sde` (1731 postings): IT `23.87` vs Unrelated `8.16` | ROC-AUC: `ats_score = 0.9126`, `skill_coverage = 0.7539`, `semantic_match = 0.9062`.
    - `track:backend` (1819 postings): IT `28.08` vs Unrelated `10.15` | ROC-AUC: `ats_score = 0.9051`, `skill_coverage = 0.7764`, `semantic_match = 0.9040`.
    - `track:data-analyst` (702 postings): IT `28.28` vs Unrelated `12.95` | ROC-AUC: `ats_score = 0.8296`, `skill_coverage = 0.6842`, `semantic_match = 0.8172`.
- **Fixture & Timing Results**:
  - Warm resume analysis timing: **`0.661 s`** (target `< 3.0 s`).
  - MERN vs Full Stack Developer (JD): **`good=97/100, weak=22/100`**.
  - MERN vs Full Stack Track (`track:full-stack`): **`good=75/100, weak=14/100`**.
  - Pytest summary: `================= 10 passed, 1 skipped, 11 warnings in 42.24s =================`
- **Endpoints**: `POST /api/resume/analyze`, `GET /api/resume/list`, `GET /api/resume/:id/file`, `DELETE /api/resume/:id`, `GET /api/resume/analysis/:analysis_id`, `GET /api/resume/history`, `POST /api/resume/:id/apply-skills`, `GET /api/roles?q=`, plus `GET /api/health` (`ocr`).

---

## 4. Not Done / Skipped
- `test_ocr_scanned_pdf_and_blank_image` was skipped because Tesseract is not installed on this machine; once Tesseract is installed, re-run `pytest` to exercise the live OCR path.

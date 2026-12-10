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
- **Calibration & Validation (`backend/scripts/validate_ats.py`)** on 300 Kaggle resumes (`150` IT vs `150` unrelated, 50/50 split):
  - Calibrated semantic bounds: `SEMANTIC_SIM_LOW = 0.1695`, `SEMANTIC_SIM_HIGH = 0.3909`.
  - Held-out mean ATS score: **IT `21.00`** vs **Unrelated `9.88`**.
  - Held-out ROC-AUC: `ats_score = 0.8736`, `semantic_match = 0.8812`, `section_completeness = 0.5196`, `skill_coverage = 0.4872`, `format_quality = 0.4352`.
  - Saved `docs/results/ats_validation.csv` and `docs/results/ats_validation_boxplot.png`.
- **Timing**: Warm resume analysis took **`0.661 s`** (target `< 3.0 s`).
- **Endpoints**: `POST /api/resume/analyze`, `GET /api/resume/list`, `GET /api/resume/:id/file`, `DELETE /api/resume/:id`, `GET /api/resume/analysis/:analysis_id`, `GET /api/resume/history`, `POST /api/resume/:id/apply-skills`, plus `GET /api/health` (`ocr`).

---

## 4. Not Done / Skipped
- `test_ocr_scanned_pdf_and_blank_image` was skipped because Tesseract is not installed on this machine; once Tesseract is installed, re-run `pytest` to exercise the live OCR path.

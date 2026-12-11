# CareerGPT — Step 4.5 Report: Module 5 (Candidate Readiness Score)

**Branch:** `feature/step4-5-crs` (from `feature/step4-4b-interview-fixes`)

## 1. Prerequisites Verified
- `resources/models/crs_baseline.joblib` (`2209` bytes) — kept strictly for methodology benchmark reference only, never used for student-facing CRS.
- `resources/models/crs_baseline_features.json` (`184` bytes).
- Checked out from `feature/step3-ml` into `feature/step4-5-crs`:
  - `ml-notebooks/crs_schema.json` (`1130` bytes)
  - `ml-notebooks/train_crs_multimodal.py` (`4227` bytes)
  - `docs/PILOT_DATA_PLAN.md` (`1809` bytes)
  - `docs/results/crs_baseline_results.csv` (`475` bytes)

## 2. Backend Implementation (`backend/modules/crs/`)
- **`config.py`**:
  - Single source of truth schema path (`ml-notebooks/crs_schema.json`).
  - Provisional equal weights (`0.2` each) for `ats_score`, `answer_quality`, `composure`, `skill_readiness`, and `academics`; minimum `2` core features required to display a score; `30`-day staleness threshold; `1` snapshot/hour history cap; `1` row/day pilot cap (`>= 4` core features); `20`/min rate limit on `POST /api/crs/recompute`.
  - Documented normalization rules (`ats_score / 100`, 4-dimension interview mean `/ 10`, `composure / 100`, `1 - skill_gap_ratio`, `(cgpa / 10) - 0.1 * backlogs + min(0.1, 0.05 * internships)` clamped to `[0, 1]`).
  - Readiness bands: `<40` Early stage, `40–59` Building, `60–79` Getting ready, `>=80` Interview ready.
- **`service.py`**:
  - Extracts normalized + raw schema features from `users.latest_scores`, `profiles`, and `coding_stats` (with collection fallbacks).
  - Supports **provisional mode** and lazy **trained mode** (`resources/models/crs_multimodal.joblib` pipeline with strict feature-list parity check against `crs_schema.json` and automatic fallback to provisional if required features are missing or mismatch occurs).
  - Computes feature contributions, unlock/improve next-best actions, and template-based `explanation_text` using `"readiness"` wording only.
  - `recompute_and_store(user_id, db)` updates `users.latest_scores.crs`, writes `crs_history` (max 1/hour), and records anonymized `crs_training_rows` when `pilot_consent` is enabled (HMAC `pseudo_id` using `PILOT_HMAC_SECRET`, zero PII).
- **`routes.py`**:
  - `GET /api/crs`, `POST /api/crs/recompute`, `GET /api/crs/history`, `GET /api/crs/methodology` (reads `docs/results/crs_baseline_results.csv`), `PUT /api/crs/pilot-consent`, `DELETE /api/crs/pilot-data`.
- **Module Hooks & Key Fix**:
  - Hooked `crs.recompute_and_store` into Module 1 (`resume/service.py`), Module 2 (`interview/service.py`), Module 3 (`skillgap/service.py`), and `profile/routes.py`.
  - Fixed `users.update_one` filter from `{"user_id": user_id}` to `{"id": user_id}` in `interview/service.py`, `jobs/service.py`, and `skillgap/service.py` so `users.latest_scores` updates properly.

## 3. Pilot Data Pipeline & Config
- Added `backend/scripts/export_pilot_rows.py`, `backend/scripts/import_panel_labels.py`, and `backend/scripts/build_training_csv.py`.
- Updated `docs/PILOT_DATA_PLAN.md`, `docs/API_CONTRACT.md`, `.gitignore`, and `backend/.env.example` (`PILOT_HMAC_SECRET=`).

## 4. Frontend Implementation (`frontend/src/`)
- **`api/crs.js`**: Added API functions for all 6 CRS endpoints.
- **`pages/CrsPage.jsx`**: Built `/app/crs` with the glowing CRS ring gauge, provisional/trained mode badge, confidence indicator, 5 core feature cards (with staleness and unlock/update links), Recharts contributions bar chart and history area chart, next-best actions, research pilot opt-in & delete controls, and methodology drawer.
- **`pages/DashboardPage.jsx`**: Wired the Dashboard CRS ring, band/mode badge, 5 feature breakdown cards, and top next-best action to real `/api/crs` data (Mentor bubble left unchanged for Step 4.6).

## 5. Verification Results
- **Backend (`pytest -q`, with `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`)**: `27 passed, 2 skipped, 13 warnings in 185.33s` (including all 5 new tests in `tests/test_crs.py` and 4 tests in `tests/test_smoke.py`; the 2 skipped tests are pre-existing environment-gated OCR/optional checks).
- **Frontend (`npm run build`)**: `vite build` succeeded (`dist/assets/index-ByOGwWhH.js`, `23.59s`).
- **Frontend (`npx vitest run`)**: `1 passed (4 tests)`.

# CareerGPT — Pilot Data Collection Plan (Multimodal CRS)

## 1. Purpose
The academic-only baseline (`04_crs_baseline.ipynb`) is trained on a 215-row MBA placement dataset and cannot validate CSE placement readiness. Once CareerGPT is deployed for a department pilot, we will train the multimodal Candidate Readiness Score (CRS) model on real student assessment sessions.

## 2. Collection Mechanism
- When a student **explicitly opts in** via `PUT /api/crs/pilot-consent` (`{"contribute": true}`, default `false`) and has at least **4 core CRS features** available, the backend stores **at most one anonymized feature row per day** in MongoDB collection `crs_training_rows` matching `ml-notebooks/crs_schema.json`:
  - `pseudo_id` (HMAC-SHA256 of `user_id` using `PILOT_HMAC_SECRET` from `backend/.env`), `created_at`, `panel_pass` (`null` until labelled), plus:
  - `ats_score`, `answer_correctness`, `answer_completeness`, `answer_relevance`, `answer_clarity`, `composure`, `skill_gap_ratio`, `cgpa`, `internships`, `backlogs`, optional `coding_solved`.
- Students can delete all of their contributed rows at any time via `DELETE /api/crs/pilot-data`.
- **Target Label (`panel_pass`):** Recorded independently by a faculty or Training & Placement (T&P) mock-panel evaluator (`1` = panel-ready, `0` = needs further preparation) for the same student session.

## 3. Sample Size & Privacy Rules
- **Minimum sample size:** At least **60 rows** (ideally **100+ rows**) before replacing the provisional equal-weight CRS formula.
- **Privacy & Consent:** Explicit opt-in consent is required (default off). No raw webcam video or audio is stored; `crs_training_rows` excludes names, emails, roll numbers, resume text, transcripts, and sensitive attributes (`gender` is never used as a model feature).
- **Label Scope:** `panel_pass` measures **mock-panel readiness**, not real campus placement outcomes.

## 4. Export, Labelling & Training Workflow
1. Export unlabelled rows: `python backend/scripts/export_pilot_rows.py --unlabelled-only --out resources/processed/pilot_export.csv`
2. Have faculty / T&P evaluators fill `panel_pass` (`0` or `1`) in the CSV.
3. Import labels back into MongoDB: `python backend/scripts/import_panel_labels.py --csv resources/processed/pilot_export.csv`
4. Build the clean training CSV: `python backend/scripts/build_training_csv.py --out resources/processed/crs_pilot_training.csv`
5. Train the multimodal model: `python ml-notebooks/train_crs_multimodal.py --csv resources/processed/crs_pilot_training.csv` (or `--mongo`), which saves `resources/models/crs_multimodal.joblib`. The backend automatically switches from provisional to trained mode once that file exists.

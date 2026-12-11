# CareerGPT — Pilot Data Collection Plan (Multimodal CRS)

## 1. Purpose
The academic-only baseline (`04_crs_baseline.ipynb`) is trained on a 215-row MBA placement dataset and cannot validate CSE placement readiness. Once CareerGPT is deployed for a department pilot, we will train the multimodal Candidate Readiness Score (CRS) model on real student assessment sessions.

## 2. Collection Mechanism
- When a consenting student completes a full assessment cycle (Resume ATS + Mock Interview + Skill Gap + Profile), the backend stores **one anonymized feature row** in MongoDB collection `crs_training_rows` matching `ml-notebooks/crs_schema.json`:
  - `ats_score`, `answer_correctness`, `answer_completeness`, `answer_relevance`, `answer_clarity`, `composure`, `skill_gap_ratio`, `cgpa`, `internships`, `backlogs`, optional `coding_solved`.
- **Target Label (`panel_pass`):** Recorded independently by a faculty or Training & Placement (T&P) mock-panel evaluator (`1` = panel-ready, `0` = needs further preparation) for the same student session.

## 3. Sample Size & Privacy Rules
- **Minimum sample size:** At least **60 rows** (ideally **100+ rows**) before replacing the provisional equal-weight CRS formula.
- **Privacy & Consent:** Explicit opt-in consent is required during onboarding. No raw webcam video or audio is stored; `crs_training_rows` excludes names, emails, roll numbers, and sensitive attributes (`gender` is never used as a model feature).
- **Label Scope:** `panel_pass` measures **mock-panel readiness**, not real campus placement outcomes.

## 4. Training Workflow
Run `ml-notebooks/train_crs_multimodal.py --csv <exported_pilot.csv>` (or `--mongo`) to train the multimodal models with repeated stratified 5-fold CV and save `resources/models/crs_multimodal.joblib`.

# CareerGPT — Results Summary & Honest Limitations

All numbers below are real measurements observed in this repository, with their source files and dates.

## 1. Master Metrics Table

| Module / Component | Metric | Measured Result | Source File | Date |
|---|---|---|---|---|
| **M2 Emotion CNN (Colab)** | `EfficientNetB2_112x112x3` FER-2013 test accuracy | `67.61%` (TTA `67.58%`) | `resources/models/emotion_metrics.json` | 2026-12-10 |
| **M2 Emotion TFLite Parity** | 500-image FER-2013 test sample accuracy (`.tflite` / `.keras`) | `66.40%` / `66.40%` (max prob diff `1.19e-06`) | `docs/STEP4_4_REPORT.md`, `tests/test_interview.py` | 2026-12-10 |
| **M2 Emotion CPU Latency** | Warmed-up 50-run inference (`.tflite` XNNPACK / `.keras`) | `.tflite`: `23.67 ms` median, `34.72 ms` p95 (`.keras`: `63.31 ms` / `83.16 ms`) | `docs/STEP4_4_REPORT.md` | 2026-12-10 |
| **M4 Job Index** | Indexed IT/software LinkedIn postings (`IndexFlatIP`, 384-d) | `7,376` postings | `docs/STEP4_2_REPORT.md`, `resources/models/jobs.faiss` | 2026-12-10 |
| **M4 Job Separation** | Held-out top-1 `match_pct` (IT vs Unrelated, `n=150/150` split) | IT `56.93` vs Unrelated `23.44`; `ROC-AUC = 0.8406` (`semantic = 0.7781`) | `docs/STEP4_2_REPORT.md`, `docs/results/jobs_validation.csv` | 2026-12-10 |
| **M4 Job Latency** | 200 recommend calls (precomputed `jobs_skills.parquet`) | `53.51 ms` median, `68.72 ms` p95 (`67.8 ms` / `80.1 ms` in `bench_perf.py`) | `docs/STEP4_2_REPORT.md`, `docs/results/perf_bench.json` | 2026-12-11 |
| **M1 ATS v3 (Full Stack)** | Held-out IT vs Unrelated (`track:full-stack`) | IT `15.52` vs Unrelated `6.63`; `ats_score AUC = 0.8178`, `skill_coverage = 0.7414`, `semantic = 0.7924` | `docs/results/ats_validation.csv` (`validate_ats.py`) | 2026-12-11 |
| **M1 ATS v3 (SDE)** | Held-out IT vs Unrelated (`track:sde`) | IT `23.87` vs Unrelated `8.16`; `ats_score AUC = 0.9126`, `skill_coverage = 0.7539`, `semantic = 0.9062` | `docs/results/ats_validation.csv` (`validate_ats.py`) | 2026-12-11 |
| **M1 ATS v3 (Backend)** | Held-out IT vs Unrelated (`track:backend`) | IT `28.08` vs Unrelated `10.15`; `ats_score AUC = 0.9051`, `skill_coverage = 0.7764`, `semantic = 0.9040` | `docs/results/ats_validation.csv` (`validate_ats.py`) | 2026-12-11 |
| **M1 ATS v3 (Data Analyst)** | Held-out IT vs Unrelated (`track:data-analyst`) | IT `28.28` vs Unrelated `12.95`; `ats_score AUC = 0.8296`, `skill_coverage = 0.6842`, `semantic = 0.8172` | `docs/results/ats_validation.csv` (`validate_ats.py`) | 2026-12-11 |
| **M1 ATS Weak Components** | Held-out `section_completeness` / `format_quality` AUC | `0.5196` / `0.4352` (near chance) | `docs/results/ats_validation.csv` (`validate_ats.py`) | 2026-12-11 |
| **M3 Skill Gap v2** | Developer-like (`n=62`) vs Unrelated (`n=100`) CORE `gap_ratio` | Mean `0.8205` vs `0.9933`; `ROC-AUC = 0.9495` | `docs/results/skillgap_validation.csv` (`validate_gap.py`) | 2026-12-11 |
| **M3 Resource Catalog** | Link-check pass rate (`check_links.py`) | `112 / 112` URLs OK (`100%`) | `docs/results/link_check.csv` | 2026-12-10 |
| **M2 STT (`base.en`, default)** | 30s & 60s TTS speech (`beam=1`, `no_prev`, `cores=6`, `vad=True`) | 30s: `5.82 s` (`WER 0.159`); 60s: `8.07 s` (`WER 0.174`) | `docs/STEP4_7_REPORT.md` (`bench_whisper.py`) | 2026-12-11 |
| **M2 STT (`base`, fallback)** | 30s & 60s TTS speech (`beam=1`, `no_prev`, `cores=6`, `vad=True`) | 30s: `5.32 s` (`WER 0.203`); 60s: `7.14 s` (`WER 0.196`) | `docs/STEP4_7_REPORT.md` (`bench_whisper.py`) | 2026-12-11 |
| **M2 Live Vosk Captions** | Socket.IO PCM stream (`sample_speech.wav`) | `26` caption events, `2816.9 ms` total stream | `backend/tests/test_interview.py` | 2026-12-11 |
| **M2 Question Relevance** | 4-profile check (`eval_question_relevance.py`, emergency mode) | `7/11` technical questions matched role/profile (MERN `3/3`, Java `3/3`, Data Analyst `1/3` string match, Non-IT `0/2`) | `docs/results/question_relevance.csv` | 2026-12-12 |
| **Mentor Agent Eval** | 12 synthetic student states (`gemini-3.5-flash-lite`) | `valid_llm = 12/12`, `91.7%` policy agreement, `1235.0 ms` mean / `1741.2 ms` p95 | `docs/results/mentor_eval.csv` (`eval_mentor.py`) | 2026-12-11 |
| **M5 CRS Baseline (MBA)** | 215-row Kaggle Campus Recruitment (`LogisticRegression`) | CV Acc `0.8400`, CV AUC `0.9353`, Holdout Acc `0.8372`, Holdout AUC `0.9590` | `docs/results/crs_baseline_results.csv` | 2026-12-10 |
| **Backend Memory (RSS)** | Boot -> All models loaded -> During interview | `167.5 MB` -> `338.6 MB` -> `429.0 MB` | `docs/results/perf_bench.json` (`bench_perf.py`) | 2026-12-11 |
| **API Latency (Warm p95)** | 30 warm calls per endpoint (`TESTING` + `CAREERGPT_NO_LLM=1`) | All endpoints `4.2 ms – 185.9 ms` p95 (cold `/api/resume/analyze`: `1181.3 ms`) | `docs/results/perf_bench.json` (`bench_perf.py`) | 2026-12-11 |
| **Frontend Bundle** | Initial JS gzip before vs after code-splitting | `263.14 kB` -> `96.74 kB` gzip (`index` + `vendor-react` + `vendor-icons`) | `vite build` | 2026-12-11 |

## 2. Limitations and Honest Wording
- **FER-2013 is not interview video:** `EfficientNetB2` (`67.61%` test accuracy) was trained on 48x48 web-scraped posed/acted facial expressions, not real student webcam interviews.
- **Composure is an unvalidated heuristic:** The composure score (`0–100`) maps 7 emotion probabilities using fixed weights (`happy=1.0, neutral=0.9, ...`). It is advisory only and has not yet been validated against faculty panel ratings.
- **CRS baseline is academic-only MBA data:** `crs_baseline.joblib` (`215` rows) is used solely as a reference benchmark in the Methodology drawer, never for student-facing CSE readiness scores. Student-facing CRS uses provisional equal weights (`0.2` each) until 60–100+ pilot rows train `crs_multimodal.joblib`.
- **CRS measures readiness, not placement probability:** CareerGPT never predicts or guarantees campus placement outcomes.
- **ATS weak sub-scores:** `section_completeness` (`AUC 0.5196`) and `format_quality` (`AUC 0.4352`) do not separate IT from non-IT resumes because non-IT resumes can also be well-formatted; overall separation comes from `skill_coverage` and `semantic_match`.
- **Job dataset scope:** `jobs.faiss` indexes a static 2023–24 sample of `7,376` LinkedIn IT/software postings (mostly US). `jobs_eval_sheet.csv` (100 rows) is awaiting team ratings for Precision@5 / nDCG@5.
- **STT & LLM human agreement:** Whisper `base.en` WER (`0.159` / `0.174`) was measured on synthetic TTS speech rather than Indian-English student voices (`eval_stt.py` is provided for team voice testing). Human-vs-LLM judge agreement has not yet been measured on `export_judge_sheet.py`.

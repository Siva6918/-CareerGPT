# CareerGPT — Step 5 Report: Integration, Speed, Safety & Demo Readiness

**Branch:** `feature/step5-integration` (from `feature/step4-7-fixes`)

## 1. Carry-Overs from Step 4.7
- **Whisper `base.en` default:** Updated `docs/MODELS.md` (`whisper-base.en/` default, `whisper-base/` fallback).
- **`llm_doctor.py` & `live_llm_smoke.py`:**
  - `GEMINI_API_KEY` (`set=True, len=53, prefix=AQ.A`) listed 27 models on `google-genai` SDK; `live_llm_smoke.py` returned `[primary_chain] ok=False fallback_reason=gemini:auth_error` (`GROQ_API_KEY` not set in `backend/.env`, so `[groq_direct]` was skipped).
- **Module 1 ATS v3 (`validate_ats.py`) & Module 3 Gap v2 (`validate_gap.py`)**:
  - `track:full-stack`: IT `15.52` vs Unrelated `6.63` | `ats_score AUC = 0.8178`, `skill_coverage = 0.7414`, `semantic_match = 0.7924`
  - `track:sde`: IT `23.87` vs Unrelated `8.16` | `ats_score AUC = 0.9126`, `skill_coverage = 0.7539`, `semantic_match = 0.9062`
  - `track:backend`: IT `28.08` vs Unrelated `10.15` | `ats_score AUC = 0.9051`, `skill_coverage = 0.7764`, `semantic_match = 0.9040`
  - `track:data-analyst`: IT `28.28` vs Unrelated `12.95` | `ats_score AUC = 0.8296`, `skill_coverage = 0.6842`, `semantic_match = 0.8172`
  - Weak components flagged: `section_completeness AUC = 0.5196`, `format_quality AUC = 0.4352` (generic structure/format does not separate IT vs non-IT).
  - Skill Gap v2 (`n=62` developer-like vs `n=100` unrelated): CORE `gap_ratio` mean `0.8205` vs `0.9933`; `ROC-AUC = 0.9495`.

## 2. Leftovers Removed
- Removed unused `MODULE_LINKS` constant containing `"Done (Mock)"` statuses from `frontend/src/pages/DashboardPage.jsx`.

## 3. Playwright E2E Suite (`e2e/`, `npm run e2e`)
- Uses isolated `MONGODB_DB=careergpt_test` (dropped before each run) and `--no-llm` mode (`CAREERGPT_NO_LLM=1`, `--live-llm` also supported).
- Chromium fake media flags (`--use-fake-ui-for-media-stream`, `--use-fake-device-for-media-stream`, `--use-file-for-fake-audio-capture=backend/tests/fixtures/sample_speech.wav`).
- **Result: `5 passed (1.3m)`** across all specs, saving 12 screenshots to `docs/screenshots/e2e/`:
  1. `1. Auth lifecycle` (`8.8s`): register, expired-token redirect, login, 3-step onboarding, empty dashboard (`01_onboarding.png`, `02_dashboard_empty.png`).
  2. `2. Resume ATS` (`8.8s`): PDF upload + scanned PNG via Tesseract OCR (`03_resume_pdf.png`, `04_resume_ocr.png`).
  3. `3. Jobs & Skill Gap` (`4.2s`): semantic job matches + 4-week roadmap (`05_jobs.png`, `06_skillgap.png`).
  4. `4. Mock Interview` (`41.6s`): self-view `videoWidth > 0`, `speechSynthesis.speak` spy, live Vosk captions, 3 questions (`transcribe`, `answer`, `finish`), final report with `Rule-based fallback` badge (`07_interview_active.png`, `08_interview_report.png`).
  5. `5. CRS, Mentor & Failure Paths` (`9.1s`): CRS recompute + history, Mentor `"Not now"` + `"Dismiss"`, simulated `500` error, and camera-denied audio-only fallback (`09_crs.png`, `10_mentor.png`, `11_error_500.png`, `12_camera_denied_audio_only.png`).
- **Bug fixed during E2E:** Eliminated a Windows `0xC0000005` native thread collision during concurrent TFLite + Whisper inference by adding `_infer_lock` & `BUILTIN_WITHOUT_DEFAULT_DELEGATES` in `emotion.py` and `_WHISPER_INFER_LOCK` & `vad_filter=False` in `stt.py`.

## 4. Performance, Memory & Frontend Bundle
- **RSS Memory (`backend/scripts/bench_perf.py` -> `docs/results/perf_bench.json`):**
  - Boot: `167.5 MB` -> All models loaded (MiniLM, FAISS, TFLite, Whisper `base.en`, Vosk): `338.6 MB` -> During interview: `429.0 MB`.
- **API Timings (cold / warm p50 / warm p95 over 30 calls, `TESTING` + `CAREERGPT_NO_LLM=1`):**
  - `GET /api/health`: `168.8 ms` / `102.1 ms` / `150.3 ms`
  - `GET /api/auth/me`: `2.7 ms` / `2.9 ms` / `4.5 ms`
  - `GET /api/roles?q=software`: `11.1 ms` / `2.9 ms` / `4.2 ms`
  - `GET /api/profile/full`: `3.5 ms` / `3.4 ms` / `5.4 ms`
  - `POST /api/resume/analyze`: `1181.3 ms` / `2.8 ms` / `185.9 ms`
  - `POST /api/jobs/recommend`: `394.5 ms` / `67.8 ms` / `80.1 ms`
  - `POST /api/skillgap/analyze`: `13.2 ms` / `6.0 ms` / `8.5 ms`
  - `GET /api/crs`: `3.5 ms` / `3.6 ms` / `4.7 ms`
  - `POST /api/mentor/next`: `6.9 ms` / `4.7 ms` / `5.9 ms`
  - `GET /api/mentor/weekly-plan`: `4.0 ms` / `4.1 ms` / `5.1 ms`
  - `GET /api/mentor/log`: `3.3 ms` / `2.9 ms` / `4.9 ms`
  - Interview cycle: `start = 4.6 ms`, `transcribe (5.6s wav) = 3372.3 ms`, `answer (overlapped judge+next) = 207.9 ms`, `finish = 6.8 ms`.
- **`GET /api/health`:** Now reports `db`, `ocr`/`tesseract`, `llm` (providers only), `whisper`, `vosk`, `emotion_model`, `faiss_indexes`.
- **Frontend Bundle (`vite build`):**
  - Before: single `index.js` `934.57 kB` (`263.14 kB` gzip).
  - After (`React.lazy` routes + `PondRipple` deferred + `manualChunks`): initial JS (`index` `36.96 kB` + `vendor-react` `53.87 kB` + `vendor-icons` `5.91 kB`) = **`96.74 kB` gzip** (`< 300 kB` target), with `vendor-recharts` (`114.02 kB` gzip), `InterviewPage` (`9.69 kB` gzip), `vendor-socket` (`13.10 kB` gzip), and `PondRipple` (`1.50 kB` gzip) lazy-loaded.

## 5. Security, Privacy & Audits
- **Auth matrix & `DELETE /api/me` (`backend/tests/test_security.py`):** Verified `401` on all 24 protected endpoints without JWT, cross-user `403`/`404` isolation, full cascade delete on `DELETE /api/me` (+ Profile UI button), and zero leaked keys/resume text/transcripts in logs.
- **Privacy text:** Updated `OnboardingPage.jsx` to state exact data-handling behaviour (resume kept until deleted, audio deleted right after transcription, video frames never stored, only question/answer text sent to AI provider, free-tier AI notice, opt-in pilot data).
- **E2E log hygiene:** `Select-String` on `docs/screenshots/e2e/backend_e2e.log` found `0` keys, `Bearer` tokens, passwords, or transcripts.
- **Audits:**
  - `npm audit fix` resolved `ws` (`high`). Remaining `8` advisories (`4 moderate`, `2 high`, `2 critical` in `react-router-dom`, `vite`/`esbuild`, `vitest`/`tinypool`) require `--force` breaking major version upgrades and were left untouched.
  - `pip-audit` is not installed in `backend/venv`.

## 6. Verification & Demo Assets
- **Full backend `pytest -q`:** **`51 passed, 0 skipped, 13 warnings in 180.50s`**.
- **Frontend:** `npm run build` (`14.07s`) + `npx vitest run` (`1 passed, 4 tests`).
- **Playwright E2E (`npm run e2e`):** **`5 passed (1.3m)`**.
- **Demo & Docs:** Added `backend/scripts/seed_demo.py` (restricted to `careergpt_demo`/`careergpt_test`), `docs/DEMO_SCRIPT.md`, `start_all.ps1`, `README.md` (with Mermaid architecture), and `docs/RESULTS_SUMMARY.md`.

## 7. Not Done / Remaining
- Lighthouse audit scores (performance/accessibility/best practices) were not run in this session.
- `pip-audit` was not installed/run in `backend/venv`.
- Live `--live-llm` E2E pass and `GROQ_API_KEY` smoke check require valid `GEMINI_API_KEY` and `GROQ_API_KEY` in `backend/.env`.

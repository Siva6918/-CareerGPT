# CareerGPT — Step 7 Report: Interview Quality Fixes

**Branch:** `feature/step7-interview-quality` (branched from `main`)

---

## 1. Root Causes Diagnosed & Fixed

### A. Wrong Transcription
1. **Worklet sample-rate / decimation bug (`frontend/public/pcm-processor.js`):** When the browser `AudioContext` ran above 16 kHz (e.g., 44.1/48 kHz), the previous worklet used nearest-neighbor `ch0[Math.floor(i * ratio)]` without interpolation and discarded fractional remainder samples at every 128-sample `process()` boundary. Replaced with continuous **linear-interpolation resampling** (`_phase`, `_prevSample`) and added peak clipping detection.
2. **Silent fallback to Vosk on weak server CPU (`backend/modules/interview/stt.py`):** `WHISPER_TIMEOUT_SEC` was 20 s; when Whisper timed out on a shared CPU, `transcribe_audio_bytes` silently returned Vosk (`vosk-model-small-en-in-0.4`). On `sample_speech.wav` (`stt_selftest.py`), Whisper `base.en` transcribed *"Python and React are used to build full stack web applications with REST APIs."* (`3297.6 ms`), whereas Vosk produced *"hi jon and react or used to build full stack web applications with a rest day the ice"* (`4856.5 ms`).
   - **Fixes:** Raised `WHISPER_TIMEOUT_SEC` to **45 s** (frontend `transcribeAudio` timeout to **50 s**), added `"Still transcribing..."` live status, marked any Vosk/low-confidence result with `low_confidence_transcript: true`, surfaced `stt_engine_label` (`"Whisper base.en"` vs `"Vosk (backup, less accurate)"`), added a **Record again** button, and disabled the 8-second auto-send when `low_confidence_transcript` is true.
3. **Lack of vocabulary biasing, VAD, and hallucination filtering:** Enabled `vad_filter=True` (`min_silence_duration_ms=600`), added `_is_hallucination_segment()` to drop silence junk (`"Thank you."`, `"Thanks for watching."`), added client-side `trimSilenceChunks()`, enforced 16 kHz mono WAV validation (`INVALID_SAMPLE_RATE`), and passed role/question `initial_prompt` + `hotwords`. Added optional `STT_PROVIDER=groq` (`whisper-large-v3-turbo`, off by default, `local` default).
4. **Dev STT Lab & Evaluation Tools:** Added `/dev/stt-lab` (`SttLabPage.jsx`, `POST /api/interview/dev/stt-lab`, `GET /api/health/stt-bench`, gated by `ENABLE_DEV_TOOLS=1`), `backend/scripts/eval_stt.py`, and `docs/STT_RECORDING_GUIDE.md`.

### B. Facial Expression Shown as Text
1. **Root Cause:** On the deployed server before model upload, `emotion_model` was `"down"` (`/api/health`). Even when `"up"`, `InterviewPage.jsx` only rendered raw `{label} ({confidence}%)` without 2-second smoothing, friendly labels, composure readout, tooltip, or toggle, and `InterviewReportPage.jsx` had only a timeline chart with no plain-text expression summary.
2. **Fixes:**
   - Live self-view chip (`data-testid="live-expression-chip"`): `Expression now: Calm (neutral) · 72%` smoothed over 2 s (`smoothEmotionWindow`), `Composure so far: XX/100 (advisory)`, `"No face detected"` / `"Camera off"` / `"Analysing..."` states, advisory tooltip, and persistent hide/show toggle (`localStorage`).
   - Report plain-text **Expression summary** (`expression_summary_text` built from templates in `service.py` — overall expression share, per-question one-line summary, composure score, and advisory note).

### C. Questions Not Following Goal / Not Dynamic
1. **Root Cause:** When Gemini/Groq failed (`auth_error` / rate limit), `EMERGENCY_BANK` only rotated generic CS categories (`dsa`, `web`, `dbms`) regardless of target role, and `generate_interview_question` did not receive a structured 5-slot session plan, `weak_topics` from prior interviews, or cross-session `prior_asked` questions.
2. **Fixes:**
   - Added `build_session_plan()` (intro tied to target role, 2 core resume skills, 1 missing CORE skill from Skill Gap, 1 project/behavioral question), `weak_topics` from the last 3 `interview_reports`, `prior_asked` from the last 3 `interview_sessions`, `skill_tag` + `reason` ("Why this question"), and `ROLE_TRACK_EMERGENCY_BANK` (Full Stack, Data Analyst, Java Backend) plus a visible emergency-bank banner in the UI.

---

## 2. Verification Results

- **STT Selftest (`backend/scripts/stt_selftest.py`):**
  - `Whisper base.en`: `3297.6 ms` — exact match (`"Python and React are used to build full stack web applications with REST APIs."`).
  - `Vosk`: `4856.5 ms` — `"hi jon and react or used to build full stack web applications with a rest day the ice"`.
- **Question Relevance (`backend/scripts/eval_question_relevance.py`, 4 profiles × 5 = 20 questions, emergency mode):**
  - Exported `docs/results/question_relevance.csv` and `docs/results/question_review_sheet.csv`.
  - Technical questions matching role/profile: `7/11` overall (MERN fresher `3/3`, Java backend `3/3`, Data Analyst `1/3` by strict `track_requirements` string match though all 3 are Data Analyst questions on SQL/Visualization/BI, Non-IT `0/2` because emergency bank has no mechanical engineering questions).
- **Frontend Unit Tests (`npx vitest run`):** `7 passed (7)` (added 3 tests for `formatExpressionLabel`, `smoothEmotionWindow`, `computeComposureScore`, and `trimSilenceChunks`).
- **Frontend Production Build (`npm run build`):** Succeeded (`2953 modules`, `SttLabPage` `2.36 kB` gzip, `InterviewPage` `9.36 kB` gzip).
- **Backend Interview Suite (`pytest -v tests/test_interview.py`):** `7 passed, 7 warnings in 327.20s` (includes `test_step7_wav_sample_rate_hallucination_expression_summary_and_plan`).
- **Not run in this turn:** Live Railway `/api/health/stt-bench` (requires deploying `feature/step7-interview-quality` with `ENABLE_DEV_TOOLS=1`) and full Playwright `npm run e2e` run (E2E spec updated with `live-expression-chip` assertion).

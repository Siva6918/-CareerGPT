# CareerGPT — Step 4.7 Report: Pre-Testing Fixes

**Branch:** `feature/step4-7-fixes` (from `feature/step4-6-mentor`)

## 1. LLM Client Diagnosis & Repair
- **Real error found (`backend/scripts/llm_doctor.py`):**
  - `GEMINI_API_KEY` (`set=True, len=53, prefix=AQ.A`) worked with both `google-genai` SDK (`client.models.list()` returned 27 models) and plain REST (`x-goog-api-key` and `?key=`).
  - The `ClientError` was **`HTTP 404 NOT_FOUND`** on `gemini-2.5-flash` (`"This model models/gemini-2.5-flash is no longer available to new users. Please update your code to use models/gemini-3.5-flash-lite"`).
  - `GROQ_API_KEY` was not set in `backend/.env` during the run.
- **Fixes in `backend/llm_client.py` & `.env.example`:**
  - Removed hard-coded `gemini-2.5-flash`; made `GEMINI_MODEL` (default `gemini-3.5-flash-lite`) and `GROQ_MODEL` (default `llama-3.3-70b-versatile`) configurable.
  - Added single retry on `429`/timeout/`5xx` (`0.5s` backoff), fallback chain (Gemini -> Groq -> module fallback), `provider_used` / `model_used` / `latency_ms` / `fallback_reason` metadata, and an in-process `temperature == 0.0` response cache (10-min TTL).
- **Fallback chain tests (`backend/tests/test_llm_client.py`):** `4 passed in 1.74s` (Gemini fails -> Groq answers; both fail -> `ALL_PROVIDERS_FAILED`; malformed JSON -> repair retry -> fallback; `temperature=0` cache hit).
- **Live smoke (`backend/scripts/live_llm_smoke.py`):**
  - `[primary_chain] ok=True provider=gemini model=gemini-3.5-flash-lite latency_ms=2248.2 fallback_reason=None`
  - `[groq_direct] skipped (GROQ_API_KEY not set in backend/.env)`
- **Mentor eval (`backend/scripts/eval_mentor.py` -> `docs/results/mentor_eval.csv`):**
  - `valid_llm = 12/12`, `invalid_fallback = 0.0%`, `agreement_when_valid = 91.7%`, `mean_latency = 1235.0 ms`, `p95_latency = 1741.2 ms`.
- **UI honesty labels:** Updated `SkillGapPage.jsx`, `MentorPage.jsx`, `DashboardPage.jsx`, and `InterviewReportPage.jsx` to display `"AI-written"` vs `"Rule-based fallback"`.

## 2. Speech (`av` Wheel, Vosk Path, Whisper Speed)
- **`av` & `requirements.txt`:**
  - Verified `av==15.1.0` has a prebuilt `cp312` Windows wheel (`av-15.1.0-cp312-cp312-win_amd64.whl`, `31.3 MB`) via `pip download --only-binary=:all:`.
  - Updated `backend/requirements.txt` to `av==15.1.0`, `pymongo==4.16.0`, and explicit `dnspython>=2.6.1` (removing `pymongo[srv]`).
  - Documented the Windows install command (`pip install torch --index-url https://download.pytorch.org/whl/cpu` then `pip install --prefer-binary --only-binary=av -r requirements.txt`) in `docs/SETUP.md` (`--only-binary=:all:` alone fails on pure-Python `srt` from `vosk`).
  - Clean temporary venv test: `torch` + `av==15.1.0` + `faster-whisper==1.2.1` + `pymongo==4.16.0` resolved cleanly, though full completion in the temp venv hit transient `pypi.org` `ReadTimeoutError`s on `/simple/pluggy/` and `/simple/cffi/`.
- **Vosk path (`backend/modules/interview/stt.py`):**
  - Added `resolve_vosk_model_dir()` supporting `VOSK_MODEL_DIR` pointing at the model folder, a parent folder with a single nested model dir, or sibling `vosk-model*` folders (validating `am/`, `conf/`, `graph/`).
  - Recommended `VOSK_MODEL_DIR=../resources/models/vosk-model-small-en-in-0.4`.
  - `stt_selftest.py` passed both Whisper (`1904.9 ms`) and Vosk (`7774.0 ms` at `resources/models/vosk-model-small-en-in-0.4`).
  - Live Socket.IO Vosk test (`test_warmup_wav_vosk_fallback_followup_and_live_captions`) ran un-skipped and **PASSED** (`26` caption events, `total_stream_ms = 2816.9`).
- **Whisper speed benchmark (`backend/scripts/bench_whisper.py`, `cpu_count=12`, `cpu_threads=6`, other heavy apps closed except IDE/test runner):**

| Config | 30s (29.59s) Time | 30s WER | 60s (59.19s) Time | 60s WER |
|---|---:|---:|---:|---:|
| `base` (default `beam=5`, `vad=True`) | `6.94s` | `0.203` | `13.43s` | `0.174` |
| **`base` (`beam=1`, `no_prev`, `cores=6`, `vad=True`)** | **`5.32s`** | **`0.203`** | **`7.14s`** | **`0.196`** |
| `base` (`beam=1`, `no_prev`, `cores=6`, `vad=False`) | `3.84s` | `0.203` | `7.02s` | `0.196` |
| `base.en` (`beam=1`, `no_prev`, `cores=6`, `vad=True`) | `5.82s` | `0.159` | `8.07s` | `0.174` |
| `tiny.en` (`beam=1`, `no_prev`, `cores=6`, `vad=True`) | `2.44s` | `0.188` | `3.41s` | `0.188` |

  - **Chosen default (updated):** `base.en` (`resources/models/whisper-base.en`, `int8`, `beam_size=1`, `condition_on_previous_text=False`, `cpu_threads=physical_cores`, `num_workers=1`, `vad_filter=True`), with `resources/models/whisper-base` (`base`) kept as automatic fallback. `base.en` cuts 30s WER from `0.203` to `0.159` and 60s WER from `0.196` to `0.174` for ~0.5–0.9s extra latency (`5.82s` / `8.07s`), still well under the `< 10s` target. `stt_selftest.py` passed with `whisper-base.en` (`3192.4 ms`) and `test_interview.py` passed (`6 passed`).
  - Updated `InterviewPage.jsx` to speak an acknowledgement while Whisper transcribes in the background and show live Vosk text (`"Polishing..."`) if Whisper takes `> 12s`.

## 3. OCR Detection (Windows)
- Updated `backend/modules/resume/parser.py` (`_resolve_tesseract_cmd`, `is_tesseract_available`) to check `TESSERACT_CMD`, then `shutil.which("tesseract")`, then `C:\Program Files\Tesseract-OCR\tesseract.exe`, and verify `tessdata/eng.traineddata`.
- `tests/test_resume.py::test_ocr_scanned_pdf_and_blank_image` ran un-skipped and **PASSED**.

## 4. `latest_scores` Regression Tests & Full Suite
- Fixed `FakeCollection.update_one` in `backend/tests/test_smoke.py` to support dotted `$set` paths (e.g. `latest_scores.ats`) like MongoDB.
- Added `backend/tests/test_latest_scores_regression.py` verifying Resume ATS, Jobs, Skill Gap, and Mock Interview each write `users.latest_scores.<module>` and trigger CRS recomputation: **PASSED**.
- **Full backend `pytest -q`:** **49 passed, 0 skipped, 13 warnings in 204.16s**.
- **Frontend (`npm run build` + `npx vitest run`):** `vite build` succeeded (`30.32s`), `1 passed (4 tests)`.

## 5. Project Hygiene & `.env` Variable Names
- `git ls-files` check for `.env`, `venv/`, `ml-env/`, `resources/models/`, `backend/uploads/`, `*.pyc`, `node_modules/`, `dist/`: **0 tracked files**.
- `git grep -nE "AIza|AQ\.|gsk_|mongodb\+srv://[^<]"`: **0 matches** in tracked files.
- Added OneDrive warning to `docs/SETUP.md` recommending `C:\dev\CareerGPT`.
- Exact `.env` variable names read by `llm_client.py` / `stt.py` / `parser.py`:
  - `GEMINI_API_KEY`, `GEMINI_MODEL`, `GROQ_API_KEY`, `GROQ_MODEL`, `LLM_TIMEOUT_SECONDS`, `LLM_RATE_LIMIT`
  - `WHISPER_MODEL`, `WHISPER_MODEL_DIR`, `WHISPER_COMPUTE`, `VOSK_MODEL_DIR`, `MAX_ANSWER_SECONDS`, `TESSERACT_CMD`

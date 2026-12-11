# CareerGPT — Step 4.4 Report (Module 2: Mock Interview)

## 1. What Was Built
- **Structured LLM Client (`backend/llm_client.py`)**:
  - Uses `google-genai` (Gemini primary) with `groq` fallback, Pydantic schema validation + 1 repair retry, 2 exponential-backoff retries on 429/5xx, timeout (`LLM_TIMEOUT_SECONDS=20`), per-user rate limiting (`LLM_RATE_LIMIT=20/min`), and zero secret/prompt logging.
- **Question Generator & Rubric Judge (`backend/modules/interview/questions.py`, `judge.py`)**:
  - Live question generation (`temperature=0.7`) tailored to role, student skills, and top 3 missing skills, with adaptive difficulty (`1–3`) and a hand-written emergency bank (`5` questions × `7` categories) when all LLMs fail.
  - Rubric judge (`temperature=0.0`, `<STUDENT_TRANSCRIPT>` untrusted-text delimiters for prompt-injection defense), rule pre-check (`< 8` words or filler-only -> `0`), and deterministic `all-MiniLM-L6-v2` semantic fallback (`scoring_mode: "fallback"`).
- **Server STT & Emotion Pipeline (`backend/modules/interview/stt.py`, `emotion.py`, `composure.py`)**:
  - Lazy `faster-whisper` (`base`, `int8`, `vad_filter=True`) with magic-byte validation and guaranteed immediate temp-file deletion (even on errors).
  - Lazy OpenCV Haar face detector (`cv2.CascadeClassifier`) + `EfficientNetB2_112x112x3` (`.tflite` default, `.keras` supported), in-memory JPEG processing, 3-frame UI smoothing, and heuristic `composure` (`None` when `< 10` face frames).
  - Endpoints + Socket.IO `/interview` (JWT-authenticated, drop-if-busy frame handler); updates `users.latest_scores.interview`.
- **Validation Scripts (`backend/scripts/`)**:
  - `judge_consistency.py`, `export_judge_sheet.py`, `eval_stt.py`, `live_llm_smoke.py`.
- **Frontend (`/app/interview`, `/app/interview/report/:id`, Dashboard)**:
  - Setup + device check (mirrored camera, AudioContext mic meter, device selectors, privacy notice, `video_audio`/`audio_only`/`text_only` modes, consent link).
  - Active interview screen (1 fps 320×240 JPEG Socket.IO stream pausing on hidden tab, MediaRecorder -> `/transcribe`, editable transcript, rubric feedback bars, covered/missing points, emergency/estimated badges, full media track cleanup on unmount).
  - Report page (`/app/interview/report/:id`) with answer quality, dimension bars, advisory composure, Recharts emotion timeline, per-question accordions, delete session, and `Practice weakest area` button. Dashboard `Interview` card wired to `user.latest_scores.interview`.

---

## 2. Installs, Parity Test & Benchmarks
- **Installed Packages (`backend/requirements.txt`)**: `tensorflow==2.21.0` (350.9 MB wheel), `opencv-python-headless==4.11.0.86` (39.4 MB), `faster-whisper==1.2.1`, `google-genai==3.9.0`, `groq==1.7.0`, `jiwer==4.0.0`, `simple-websocket==1.1.0`, `numpy==2.2.6`, `pydantic==2.14.4` (`pip check`: `No broken requirements found.`).
- **Emotion Preprocessing Parity (`test_emotion_parity_500_sample_and_benchmark`)**:
  - 20 FER-2013 test images (`backend` preprocessing vs raw `.keras` model): **`max_diff = 1.07e-06`** (`< 1e-4` threshold).
  - 500-image FER-2013 `test/` sample accuracy: **`0.6640` (66.40%)** (consistent with full Colab test accuracy `67.61%`).
- **Emotion CPU Inference Latency (warmed up, 50 runs)**:
  - `.keras` (`tf.function`): **median `69.38 ms` | p95 `93.09 ms`**
  - `.tflite` (`tf.lite.Interpreter` XNNPACK, set as default): **median `16.13 ms` | p95 `20.07 ms`**
- **Pytest (`tests/test_interview.py`)**: **`5 passed, 7 warnings in 145.26s`** (LLM mocked; covers fallback/repair/rate-limit/no-secret-logs, judge + prompt injection + MiniLM fallback, consent/one-active-session/ownership/delete/audio-cleanup, emotion parity/500-sample/benchmark, and Socket.IO JWT auth).
- **Frontend build**: `npm run build` passed (`vite build`, `dist/assets/index-BLJYP8kY.js 893.70 kB`).

---

## 3. Endpoints & `.env` Updates
- **Endpoints**: `POST /api/interview/start`, `POST /api/interview/transcribe`, `POST /api/interview/answer`, `POST /api/interview/finish`, `GET /api/interview/sessions`, `GET /api/interview/report/:id`, `DELETE /api/interview/session/:id`, and Socket.IO `/interview`.
- **`.env.example` additions** (add to your `backend/.env`): `GEMINI_MODEL`, `GROQ_API_KEY`, `GROQ_MODEL`, `WHISPER_MODEL=base`, `WHISPER_COMPUTE=int8`, `MAX_ANSWER_SECONDS=120`, `LLM_TIMEOUT_SECONDS=20`, `LLM_RATE_LIMIT=20`.

---

## 4. Untested / Manual Steps Remaining
- **Live Camera/Mic & Real LLM Walkthrough**: Live 5-question browser session with real webcam/microphone, 60s Whisper STT timing, and `live_llm_smoke.py` / `judge_consistency.py` require your real `GEMINI_API_KEY` + `GEMINI_MODEL` in `backend/.env` and an interactive browser.
- **Human Evaluations**: `export_judge_sheet.py` and `eval_stt.py` are ready for your team to record 10 short answers and rate 30 stored answers.

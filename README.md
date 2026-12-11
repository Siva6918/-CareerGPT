# CareerGPT

An AI career mentoring and placement readiness platform built with **React + Vite + Tailwind CSS**, **Flask + Socket.IO**, and **MongoDB**, combining five assessment modules with a guard-railed Mentor Agent.

## Architecture

```mermaid
flowchart LR
    UI["React SPA (Vite + Tailwind)"] -->|REST + JWT| API["Flask API (/api/*)"]
    UI -->|Socket.IO /interview| WS["Real-time Audio/Video"]
    API --> M1["M1: Resume ATS (MiniLM + Tesseract OCR)"]
    API --> M2["M2: Mock Interview (Whisper base.en + LLM Judge)"]
    WS --> M2V["Vosk Live Captions + EfficientNetB2 TFLite"]
    API --> M3["M3: Skill Gap & 4-Week Roadmap"]
    API --> M4["M4: Job Recommender (FAISS 7,376 postings)"]
    API --> M5["M5: Candidate Readiness Score (CRS)"]
    API --> MA["Mentor Agent (Policy + LLM Guardrail)"]
    API --> DB[(MongoDB + GridFS)]
```

## Quick Setup (10 Commands)

```powershell
# 1. Move repo outside OneDrive (recommended, e.g. C:\dev\CareerGPT)
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install --prefer-binary --only-binary=av -r requirements.txt
copy .env.example .env   # fill in MONGODB_URI, JWT_SECRET, PILOT_HMAC_SECRET, GEMINI_API_KEY
python scripts/download_models.py
cd ..\frontend
npm install
cd ..
.\start_all.ps1
```

## Environment Variables (`backend/.env`, names only)
- **Core:** `MONGODB_URI`, `MONGODB_DB` (optional override), `JWT_SECRET`, `PILOT_HMAC_SECRET`, `FLASK_ENV`, `PORT`, `CORS_ORIGIN`, `MAX_UPLOAD_MB`
- **LLM:** `GEMINI_API_KEY`, `GEMINI_MODEL`, `GROQ_API_KEY`, `GROQ_MODEL`, `LLM_TIMEOUT_SECONDS`, `LLM_RATE_LIMIT`
- **Speech & OCR:** `MODELS_DIR`, `WHISPER_MODEL`, `WHISPER_MODEL_DIR`, `WHISPER_COMPUTE`, `VOSK_MODEL_DIR`, `STT_LIVE`, `FOLLOW_UPS`, `SILENCE_STOP_SECONDS`, `MAX_ANSWER_SECONDS`, `TESSERACT_CMD`
- **Optional:** `GITHUB_TOKEN`
- **Frontend (`frontend/.env`):** `VITE_API_URL`

## Running Tests & Verification
- **Backend unit/integration tests:** `cd backend; .\venv\Scripts\pytest.exe -q`
- **Frontend unit tests & build:** `cd frontend; npm test; npm run build`
- **End-to-end Playwright suite (isolated `careergpt_test` DB):** `cd frontend; npm run e2e`
- **Link catalog check (run before demo):** `cd backend; .\venv\Scripts\python.exe scripts/check_links.py`
- **Production deployment & viva backup:** see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/RUNBOOK.md](docs/RUNBOOK.md)

## Known Limitations
- **CRS** is a readiness indicator (provisional equal weights until 60–100+ pilot rows train `crs_multimodal.joblib`), not a placement probability.
- **Composure** from FER-2013 (`EfficientNetB2`) is an advisory expression heuristic, not a clinical or panel-validated nervousness score.
- **Job dataset** is a static 2023–24 sample of 7,376 IT/software LinkedIn postings (mostly US).
- **STT & LLM:** Whisper `base.en` WER was measured on TTS speech; real Indian-English speaker accuracy should be checked with `backend/scripts/eval_stt.py`.

## Team & Guide
- **Project:** CareerGPT — Final Year Project, RGMCET
- **Team & Guide:** *(Add team member names, roll numbers, and faculty guide name before final submission)*

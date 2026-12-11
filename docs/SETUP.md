# CareerGPT — Setup Guide

## 1. Folder Location (Important on Windows)
Avoid keeping the repository inside **OneDrive** (for example `OneDrive\Desktop\...`). OneDrive locks and syncs thousands of files in `venv/`, `node_modules/`, and `resources/models/`, which can cause Git `spawn UNKNOWN` errors and model file locks. Clone or copy the repository to a local non-synced directory such as `C:\dev\CareerGPT`.

## 2. Backend Setup (Python 3.11 or 3.12)
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install --prefer-binary --only-binary=av -r requirements.txt
```
> `--only-binary=av` + `--prefer-binary` ensures prebuilt Windows wheels (including `av==15.1.0` for `faster-whisper==1.2.1`) are installed without requiring Visual Studio C++ build tools, while allowing pure-Python packages like `srt` (a `vosk` dependency) to install cleanly.

## 3. Environment Variables (`backend/.env`)
Copy `backend/.env.example` to `backend/.env` and fill in your values:
- `GEMINI_API_KEY` (required for live LLM features)
- `GEMINI_MODEL` (default: `gemini-3.5-flash-lite`)
- `GROQ_API_KEY` (optional fallback)
- `GROQ_MODEL` (default: `llama-3.3-70b-versatile`)
- `MONGODB_URI`, `JWT_SECRET`, `PILOT_HMAC_SECRET`
- `WHISPER_MODEL`, `WHISPER_MODEL_DIR`, `WHISPER_COMPUTE`
- `VOSK_MODEL_DIR` (e.g. `../resources/models/vosk-model-small-en-in-0.4`)
- `TESSERACT_CMD` (optional; Windows default `C:\Program Files\Tesseract-OCR\tesseract.exe` is auto-detected)

## 4. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```

## 5. Production Deployment
See [docs/DEPLOYMENT.md](DEPLOYMENT.md) for Docker Compose + Caddy HTTPS deployment (Target A) and the Windows + Cloudflare Tunnel viva backup (Target B).

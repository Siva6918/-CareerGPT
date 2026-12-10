# CareerGPT — Step 2 Report

## 1. What Was Built

### A. API Contract
- Documented in `docs/API_CONTRACT.md` with standard error shape (`error.code`, `error.message`, `error.fields`), JWT Bearer auth, and `"mock": true` markers on all module responses.

### B. Flask Skeleton (`backend/`)
- **Environment**: Python `3.12.4` virtual environment at `backend/venv` (since system default Python is `3.14.6`).
- **Core**: Application factory `create_app()` (`backend/app/__init__.py`), entry point `backend/run.py`, config from `backend/.env` (`backend/app/config.py`), standard Pydantic validation & upload-size error handlers (`backend/app/errors.py`), PyMongo + `certifi` TLS + unique indexes on `users.email`, `profiles.user_id`, and `onet_roles.soc_code` (`backend/app/extensions.py`), and `backend/llm_client.py` stub.
- **Blueprints & Services**: `health`, `auth`, `profile`, `roles` (reads `onet_roles` with 15-role static fallback), `resume`, `jobs`, `skillgap`, `interview` (including Socket.IO `/interview` `frame` -> `emotion` in-memory handler), `crs`, and `mentor`.
- **Tests**: `backend/tests/test_smoke.py` covering health, register/login/me, profile validation (`cgpa` 0–10), roles search, and all mock module endpoints.

### C. Frontend Shell (`frontend/`)
- **Design System**: Dark-theme tokens in `src/styles/tokens.css`, Tailwind config in `tailwind.config.js`, Google Fonts (`Anta`, `Ballet`, `Patrick Hand`, `JetBrains Mono`) in `index.html`, `<Script>` component, and `/dev/styleguide` dev page.
- **Pond Ripple**: `<PondRipple />` fixed `<canvas>` overlay (`src/config/ui.js` toggle, throttled pointer move, double-ring click/tap, max 20 ripples, `prefers-reduced-motion` support, touch tap-only) plus `<HeroWebGLBg />` WebGL water displacement on the Landing hero background.
- **Branding & Media**: Copied logo to `frontend/public/logo.png`, generated `16x16`, `32x32`, and `180x180` favicons, added `frontend/scripts/sync-assets.mjs` (`predev` / `prebuild`) and `src/config/videoCaptions.json` (graceful placeholder when 0 videos exist in `resources/data/`).
- **Pages & Routing**: Public (`/`, `/login`, `/register`, `/dev/styleguide`), Onboarding (`/onboarding` 3-step wizard shown once until `onboarding_done` is true), and Protected App Shell (`/app/dashboard`, `/app/resume`, `/app/interview`, `/app/skillgap`, `/app/jobs`, `/app/crs`, `/app/mentor`, `/app/profile`) with responsive mobile drawer.

---

## 2. How to Run

### Backend (port 5000)
```powershell
cd CareerGPT\backend
.\venv\Scripts\python.exe run.py
```

### Frontend (port 5173)
```powershell
cd CareerGPT\frontend
npm run dev
```

### Backend Smoke Tests
```powershell
CareerGPT\backend\venv\Scripts\pytest.exe CareerGPT\backend\tests\test_smoke.py -v
```

---

## 3. Mock Endpoints (Step 2)
- `POST /api/resume/analyze`
- `POST /api/jobs/recommend`
- `POST /api/skillgap/analyze`
- `POST /api/interview/start`
- `POST /api/interview/answer`
- `POST /api/interview/finish`
- Socket.IO `/interview` (`frame` -> `emotion`)
- `GET /api/crs`
- `POST /api/mentor/next`

---

## 4. Verification & Limitations
- **Passed**: `pytest` smoke tests (`3 passed`), `npm run build` (`vite build` + `sync-assets.mjs` with 0 videos), and live `GET http://127.0.0.1:5000/api/health` returning `{"db": "up", "status": "ok", "version": "0.2.0"}`.
- **Not Completed**: Automated browser UI walkthrough was blocked because Chrome remote debugging (`DevToolsActivePort`) was not enabled on the host. Manual verification in Chrome at `http://localhost:5173` is recommended.

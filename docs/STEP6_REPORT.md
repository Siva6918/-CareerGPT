# CareerGPT — Step 6 Deployment Report

**Branch:** `feature/step6-deploy` (branched from `feature/step5-integration`)

---

## 1. ARM64 (`aarch64`) Wheel Compatibility Table

Checked against PyPI JSON wheel metadata (`cp312` / `abi3` / `py3-none` for `aarch64`) and `pip install --dry-run --only-binary=:all:` (`torch` on `https://download.pytorch.org/whl/cpu`) for Python 3.12:

| Package | Version | `aarch64` Wheel | Wheel Tag / Notes |
|---|---|---|---|
| `tensorflow` | `2.21.0` | **YES** | `manylinux_2_27_aarch64` (Debian Bookworm `python:3.12-slim` compatible) |
| `torch` | `2.15.0+cpu` | **YES** | `manylinux_2_28_aarch64` (CPU index) |
| `faiss-cpu` | `1.10.0` | **YES** | `manylinux_2_28_aarch64` |
| `ctranslate2` | `4.9.2` | **YES** | `manylinux_2_28_aarch64` |
| `onnxruntime` | `1.32.0` | **YES** | `manylinux_2_28_aarch64` |
| `vosk` | `0.3.45` | **YES** | `py3-none-manylinux2014_aarch64` |
| `av` | `15.1.0` | **YES** | `cp312-manylinux_2_28_aarch64` |
| `PyMuPDF` | `1.25.3` | **YES** | `cp39-abi3-manylinux2014_aarch64.manylinux_2_17_aarch64` |
| `opencv-python-headless` | `4.11.0.86` | **YES** | `cp37-abi3-manylinux_2_17_aarch64.manylinux2014_aarch64` |
| `pyarrow` | `19.0.1` | **YES** | `cp312-manylinux_2_17_aarch64.manylinux2014_aarch64` |
| `numpy` | `2.2.6` | **YES** | `cp312-manylinux_2_17_aarch64.manylinux2014_aarch64` |
| `scipy` | `1.15.2` | **YES** | `cp312-manylinux_2_17_aarch64.manylinux2014_aarch64` |
| `scikit-learn` | `1.10.0` | **YES** | `cp312-manylinux_2_27_aarch64.manylinux_2_28_aarch64` |
| `tokenizers` | `0.22.2` | **YES** | `cp39-abi3-manylinux_2_17_aarch64.manylinux2014_aarch64` |
| `safetensors` | `0.8.0` | **YES** | `cp310-abi3-manylinux_2_17_aarch64.manylinux2014_aarch64` |
| `cryptography` | `51.0.1` | **YES** | `cp311-abi3-manylinux2014_aarch64.manylinux_2_17_aarch64` |
| `bcrypt` | `4.2.1` | **YES** | `cp37-abi3-manylinux_2_17_aarch64.manylinux2014_aarch64` |
| `grpcio` | `1.86.0` | **YES** | `cp312-manylinux2014_aarch64.manylinux_2_17_aarch64` |
| `h5py` | `3.14.0` | **YES** | `cp312-manylinux_2_17_aarch64.manylinux2014_aarch64` |

**Result:** 19/19 packages have prebuilt `aarch64` wheels at the exact pinned/installed versions. No ML version downgrades or LiteRT swaps were needed. `gunicorn==23.0.0` was added to `backend/requirements.txt`.

---

## 2. Files Added / Updated

- **Backend container & production config:**
  - `backend/wsgi.py` (Gunicorn entry point: `-w 1 --threads 50 --timeout 120 --bind 0.0.0.0:8000`)
  - `backend/Dockerfile` (`python:3.12-slim`, `tesseract-ocr`, `tesseract-ocr-eng`, `libgomp1`, `libglib2.0-0`, non-root user `careergpt`, CPU PyTorch wheel, `HEALTHCHECK` on `/api/health`)
  - `backend/.dockerignore`
  - `backend/app/config.py`: `APP_ENV=production` HTTPS cookie/JWT flags, `FRONTEND_ORIGIN` / `JWT_SECRET_KEY` support, `MAX_CONTENT_LENGTH` sized to allow 10 MB WAV audio while `MAX_UPLOAD_MB` stays 5 MB for resumes, and `validate_production_env()` startup guard (prints missing variable names only, never values).
  - `backend/app/__init__.py`: `ProxyFix(x_for=1, x_proto=1, x_host=1, x_prefix=1)` and background warm-up thread for MiniLM, FAISS, emotion model, and STT (`DISABLE_WARMUP=1` supported for tests).
  - `backend/modules/health/routes.py`: reports `"warming"` while background warm-up is running, `"degraded"` if DB is down, `"ok"` otherwise, plus `warmup` status object.
  - `.env.production.example`: template of production variable names and safe defaults (no secrets).
- **Single-origin frontend & Caddy/Compose:**
  - `frontend/src/api/client.js`, `frontend/src/components/PortfolioView.jsx`, `frontend/src/pages/InterviewPage.jsx`: unified `API_BASE` so production builds (`VITE_API_URL=/` or unset) use relative `/api` and `/socket.io`.
  - `frontend/vite.config.js`: added `/api` and `/socket.io` (`ws: true`) proxy in `server` and `preview` for Target B (Cloudflare Tunnel).
  - `deploy/Caddyfile`: automatic HTTPS for `{$DOMAIN}`, SPA fallback, `/assets/*` immutable cache, `no-cache` for `index.html`, security/CSP/Permissions-Policy headers, and query/Authorization/Cookie redaction in Caddy logs.
  - `deploy/Dockerfile.caddy`: multi-stage Node 20 build (`VITE_API_URL=/`) -> `caddy:2-alpine`.
  - `deploy/docker-compose.yml`: `api` + `caddy` services, ports `80`/`443` only, read-only `/srv/careergpt/models` mount, `json-file` log rotation (`10m`, `3` files).
- **VM, backup, verification, and docs:**
  - `deploy/setup_vm.sh`, `deploy/package_models.ps1`, `deploy/fetch_models.sh`, `deploy/deploy.sh`, `deploy/rollback.sh`, `deploy/duckdns_update.sh`, `deploy/duckdns.timer.example`, `deploy/backup.sh`, `deploy/run_local_demo.ps1`, `deploy/smoke_prod.py`
  - `docs/DEPLOYMENT.md`, `docs/RUNBOOK.md`, updated `README.md` and `docs/SETUP.md`

---

## 3. Verification & Security Checklist Results

- **Docker Compose config validation:** `docker compose -f deploy/docker-compose.yml --env-file .env.production.example config --quiet` -> `compose_config_ok=True`.
- **Frontend single-origin build (`VITE_API_URL=/`):** `npm run build` succeeded (`2952 modules transformed`, `dist/assets/index-V9FuJ1DW.js` `36.97 kB` gzip).
- **Frontend unit tests (`npx vitest run`):** `4 passed (4)`.
- **Backend test suite (`pytest -v --tb=short`):** `54 passed, 13 warnings in 184.25s` (includes 3 new tests in `backend/tests/test_prod_config.py`).
- **Secret scan (`git grep`):** 0 real keys/URIs in tracked files (only synthetic test fixture `"AQ.FakeSecretKeyForLogLeakTest12345"` in `backend/tests/test_security.py`).
- **Frontend `npm audit --omit=dev`:** `{"info":0,"low":0,"moderate":1,"high":1,"critical":0,"total":2}` (dev-only/transitive advisories; 0 critical).
- **Live Docker Compose build & `deploy/smoke_prod.py`:** **Not run locally** because the Docker Desktop daemon (`//./pipe/dockerDesktopLinuxEngine`) is not running on this Windows host. Run `docker compose -f deploy/docker-compose.yml up -d --build` and `python deploy/smoke_prod.py --base-url https://<your-domain>` on the target VM (or after starting Docker Desktop locally).

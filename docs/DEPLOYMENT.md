# CareerGPT Deployment Guide

CareerGPT is deployed as a **single-origin HTTPS** application behind Caddy on an always-on Ubuntu VM (Target A: Oracle Cloud Ampere A1 Always-Free, `linux/arm64`, 4 OCPU / 24 GB RAM), with a **Windows laptop + Cloudflare Tunnel** backup (Target B) for the viva.

## Architecture

```mermaid
flowchart LR
    U["Student Browser (HTTPS)"] -->|":443 (TLS / Let's Encrypt)"| C["Caddy (caddy:2-alpine)"]
    C -->|"Static SPA (/srv/www)"| SPA["React + Vite Bundle"]
    C -->|"Reverse Proxy (/api/*, /socket.io/*)"| API["Gunicorn (-w 1 --threads 50)<br/>Flask + Socket.IO :8000"]
    API -->|"Read-only Mount"| M["/srv/careergpt/models"]
    API -->|"TLS + IP Allowlist"| DB[("MongoDB Atlas M0")]
    API -->|"HTTPS"| LLM["Gemini / Groq API"]
```

## Target A: Cloud VM Deployment (Oracle Cloud Ampere A1 / Ubuntu)

### 1. Provision the VM & Network
1. Create an **Ubuntu 22.04 or 24.04** VM (Oracle Cloud Always-Free Ampere A1 `VM.Standard.A1.Flex`, 4 OCPU, 24 GB RAM, `arm64`, or `amd64`).
2. In **Oracle Cloud VCN → Security List → Ingress Rules**, allow:
   - `TCP 22` (SSH, ideally restricted to your IP)
   - `TCP 80` (`0.0.0.0/0`, needed for Let's Encrypt HTTP-01 + redirect)
   - `TCP 443` (`0.0.0.0/0`, HTTPS)
   - Do **NOT** open `5000` or `8000`.
3. In **MongoDB Atlas → Network Access**, add the VM's public IP address.

### 2. Configure Free DuckDNS Subdomain
1. Create a subdomain at duckdns.org (e.g., `careergpt.duckdns.org`) pointing to the VM's public IP.
2. On the VM, create `/srv/careergpt/duckdns.env` (`chmod 600`) with `DUCKDNS_SUBDOMAIN` and `DUCKDNS_TOKEN`, and install the systemd timer from `deploy/duckdns.timer.example`.

### 3. Bootstrap the VM
```bash
git clone https://github.com/<your-org>/CareerGPT.git /srv/careergpt/app
cd /srv/careergpt/app
sudo bash deploy/setup_vm.sh
```
Check `sudo iptables -L INPUT --line-numbers` on Oracle Ubuntu and ensure ports 80 and 443 are accepted before any `REJECT` rule (see `setup_vm.sh` output).

### 4. Package & Upload Models (Never Committed to Git)
On your Windows laptop:
```powershell
powershell -ExecutionPolicy Bypass -File deploy\package_models.ps1
scp deploy\dist\careergpt-models.tar.gz deploy\dist\careergpt-models.sha256 careergpt@<VM_IP>:/srv/careergpt/
```
On the VM:
```bash
bash /srv/careergpt/app/deploy/fetch_models.sh
```

### 5. Configure Production Secrets & Deploy
On the VM (as `careergpt` user):
```bash
cd /srv/careergpt/app
cp .env.production.example .env.production
chmod 600 .env.production
# Fill in DOMAIN, FRONTEND_ORIGIN, MONGODB_URI, JWT_SECRET_KEY, PILOT_HMAC_SECRET, GEMINI_API_KEY, GROQ_API_KEY
bash deploy/deploy.sh main
```
Caddy automatically obtains and renews the Let's Encrypt TLS certificate for `DOMAIN`.

### 6. Verify Production
From your laptop:
```bash
python deploy/smoke_prod.py --base-url https://<your-domain>
```

### 7. Updates, Rollback & Backups
- **Update:** `bash /srv/careergpt/app/deploy/deploy.sh main`
- **Rollback:** `bash /srv/careergpt/app/deploy/rollback.sh`
- **Backup (daily cron):** `0 2 * * * /srv/careergpt/app/deploy/backup.sh` (7-day gzipped `mongodump` retention in `/srv/careergpt/backups`).

## Costs & Free-Tier Limits
- **Oracle Cloud Ampere A1 Always-Free:** \$0/month (4 OCPU, 24 GB RAM, 200 GB block volume).
- **DuckDNS + Let's Encrypt (via Caddy):** \$0/month.
- **MongoDB Atlas M0:** \$0/month (512 MB storage, shared cluster).
- **Gemini / Groq free tiers:** \$0/month (subject to RPM/RPD limits; in-process rate limiter + fallback chain active).

## Target B: Viva Backup (Windows Laptop + Cloudflare Tunnel)
If the VM or venue network blocks the cloud host during the viva:
```powershell
winget install --id Cloudflare.cloudflared   # once
powershell -ExecutionPolicy Bypass -File deploy\run_local_demo.ps1
```
This starts the local backend + single-origin Vite proxy and opens an HTTPS `trycloudflare.com` tunnel (required for browser `getUserMedia` camera/mic access).

---

## Target C: Railway (Backend) + Vercel (Frontend)

### 1. Package Models for Railway
1. On your laptop, create `deploy/dist/careergpt-models.tar.gz`:
   ```powershell
   powershell -ExecutionPolicy Bypass -File deploy\package_models.ps1
   ```
2. Upload `careergpt-models.tar.gz` to a direct-download location (for example a private GitHub Release asset or Google Drive/R2 direct link) and copy its URL (`MODELS_ARCHIVE_URL`).

### 2. Deploy Backend on Railway
1. Create a new Railway project from your GitHub repo (`Siva6918/-CareerGPT`), branch `main`.
2. In **Service → Settings → General**, set **Root Directory** to `backend` (Railway automatically uses `backend/railway.toml` and `backend/Dockerfile`).
3. In **Service → Volumes**, attach a Volume mounted at `/srv/careergpt/models` (at least 2 GB).
4. In **Service → Variables**, add:
   - `APP_ENV=production`
   - `FRONTEND_ORIGIN=https://<your-vercel-app>.vercel.app` (update after Vercel deploy)
   - `MONGODB_URI`, `MONGODB_DB=careergpt`
   - `JWT_SECRET_KEY`, `PILOT_HMAC_SECRET`
   - `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`
   - `GROQ_API_KEY`, `GROQ_MODEL=llama-3.3-70b-versatile`
   - `MODELS_DIR=/srv/careergpt/models`
   - `MODELS_ARCHIVE_URL=<direct-download-url-to-careergpt-models.tar.gz>`
   - `WHISPER_MODEL=base.en`, `WHISPER_MODEL_DIR=/srv/careergpt/models/whisper-base.en`, `VOSK_MODEL_DIR=/srv/careergpt/models/vosk-model-small-en-in-0.4`, `EMOTION_BACKEND=tflite`
5. Generate a public domain in **Service → Settings → Networking** (e.g. `https://careergpt-api.up.railway.app`).
6. In **MongoDB Atlas → Network Access**, allow `0.0.0.0/0` (Railway egress IPs are dynamic).

### 3. Deploy Frontend on Vercel
1. Import `Siva6918/-CareerGPT` into Vercel (`main` branch).
2. Set **Root Directory** to `frontend` (Framework: **Vite**, Build Command: `npm run build`, Output Directory: `dist`). `frontend/vercel.json` handles SPA rewrites and camera/mic `Permissions-Policy`.
3. Add Environment Variable:
   - `VITE_API_URL=https://<your-railway-domain>.up.railway.app`
4. Deploy, copy your `https://<your-vercel-app>.vercel.app` URL, and set it as `FRONTEND_ORIGIN` on Railway (redeploy Railway if needed).

### 4. Verify
```powershell
python deploy\smoke_prod.py --base-url https://<your-railway-domain>.up.railway.app --skip-port-check
```

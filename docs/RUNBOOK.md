# CareerGPT Operations Runbook

## 1. Quick Health & Container Status

```bash
cd /srv/careergpt/app
docker compose -f deploy/docker-compose.yml ps
curl -fsS https://<your-domain>/api/health | jq .
```

Expected `status`: `"ok"` (or `"warming"` for the first ~30–60s after container start while Whisper/Vosk/MiniLM load in the background).

## 2. Viewing Logs (No Secrets or Bodies Logged)

```bash
docker compose -f deploy/docker-compose.yml logs -f --tail=100 api
docker compose -f deploy/docker-compose.yml logs -f --tail=100 caddy
```

## 3. Common Incident Fixes

### A. API container restarting or out of memory
1. Check memory and swap: `free -h` and `docker stats --no-stream`.
2. Ensure the 4 GB swapfile is active (`swapon --show`).
3. Confirm Gunicorn is running with **1 worker** (`-w 1 --threads 50`) so models are loaded once.

### B. HTTPS certificate or DuckDNS failure
1. Verify DuckDNS points to the VM public IP: `dig +short <your-domain>`.
2. Manually trigger DuckDNS update: `bash /srv/careergpt/app/deploy/duckdns_update.sh`.
3. Check ports 80 and 443 are open in both UFW (`sudo ufw status`), Oracle iptables (`sudo iptables -L INPUT --line-numbers`), and the Oracle Cloud VCN Security List.
4. Restart Caddy to retry ACME challenge: `docker compose -f deploy/docker-compose.yml restart caddy`.

### C. MongoDB Atlas connection down (`db: "down"`)
1. Confirm the VM's current public IP is in MongoDB Atlas → Network Access.
2. Verify `MONGODB_URI` in `/srv/careergpt/app/.env.production` (do not print it).

### D. LLM rate limit or retired model (`llm.status: "down"` or fallback active)
1. Run model check inside the container:
   ```bash
   docker compose -f deploy/docker-compose.yml exec api python scripts/llm_doctor.py
   ```
2. Update `GEMINI_MODEL` or `GROQ_MODEL` in `.env.production` and restart `api`:
   ```bash
   docker compose -f deploy/docker-compose.yml up -d api
   ```

## 4. Deploy, Rollback, and Backup

- **Deploy latest `main`:** `bash /srv/careergpt/app/deploy/deploy.sh main`
- **Rollback to previous SHA:** `bash /srv/careergpt/app/deploy/rollback.sh`
- **Manual DB backup:** `bash /srv/careergpt/app/deploy/backup.sh`
- **Test restore (dry run):**
  ```bash
  source /srv/careergpt/app/.env.production
  mongorestore --uri="$MONGODB_URI" --nsInclude="careergpt_restore_test.*" --archive="/srv/careergpt/backups/<file>.archive.gz" --gzip --dryRun
  ```

## 5. Viva Backup (Target B: Windows Laptop + Cloudflare Tunnel)

If the cloud VM or internet is unreachable during the viva:
```powershell
powershell -ExecutionPolicy Bypass -File deploy\run_local_demo.ps1
```
Share the printed `https://*.trycloudflare.com` URL.

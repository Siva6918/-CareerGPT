# CareerGPT — Start Backend + Frontend + Health Check (Windows)
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting CareerGPT backend..." -ForegroundColor Cyan
$backendCmd = "cd `"$RepoRoot\backend`"; `$env:HF_HUB_OFFLINE='1'; `$env:TRANSFORMERS_OFFLINE='1'; .\venv\Scripts\python.exe run.py"
Start-Process powershell -ArgumentList "-NoExit", "-Command", $backendCmd

Write-Host "Starting CareerGPT frontend..." -ForegroundColor Cyan
$frontendCmd = "cd `"$RepoRoot\frontend`"; npm run dev"
Start-Process powershell -ArgumentList "-NoExit", "-Command", $frontendCmd

Write-Host "Waiting for backend health check on http://127.0.0.1:5000/api/health ..." -ForegroundColor Yellow
for ($i = 0; $i -lt 60; $i++) {
    try {
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:5000/api/health" -TimeoutSec 3
        Write-Host ("Backend UP: " + ($health | ConvertTo-Json -Compress)) -ForegroundColor Green
        Start-Process "http://localhost:5173"
        exit 0
    } catch {
        Start-Sleep -Seconds 2
    }
}
Write-Host "Backend did not respond within 120s. Check the backend terminal window." -ForegroundColor Red
exit 1

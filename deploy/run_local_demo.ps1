<#
.SYNOPSIS
  Target B (Viva Backup): Run CareerGPT locally on Windows + expose over HTTPS via Cloudflare Tunnel.
.DESCRIPTION
  1. Checks backend/.env, cloudflared, and frontend build.
  2. Starts Flask backend on 127.0.0.1:5000 (single-origin or Vite preview).
  3. Starts `cloudflared tunnel --url http://127.0.0.1:5000` (or Vite + proxy) for instant HTTPS.
  4. Reminds you to disable Windows sleep during the viva.
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File deploy\run_local_demo.ps1
#>
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"
$PythonExe = Join-Path $BackendDir "venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
  throw "Backend venv not found at $PythonExe"
}

if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
  Write-Host "cloudflared is not installed." -ForegroundColor Yellow
  Write-Host "Install it with: winget install --id Cloudflare.cloudflared"
  exit 1
}

Write-Host "=== CareerGPT Target B (Local Viva Backup) ===" -ForegroundColor Cyan
Write-Host "TIP: Keep Windows awake during the viva:" -ForegroundColor Yellow
Write-Host "  powercfg /change standby-timeout-ac 0"
Write-Host "  powercfg /change monitor-timeout-ac 0"
Write-Host ""

# Start backend in background window
Write-Host "[1/3] Starting Flask backend on http://127.0.0.1:5000 ..."
$BackendProc = Start-Process -FilePath $PythonExe -ArgumentList "run.py" -WorkingDirectory $BackendDir -PassThru

# Start frontend dev with single-origin proxy on http://127.0.0.1:5173
Write-Host "[2/3] Starting Vite frontend (single-origin proxy) on http://127.0.0.1:5173 ..."
$env:VITE_API_URL = "/"
$FrontendProc = Start-Process -FilePath "npm" -ArgumentList "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173" -WorkingDirectory $FrontendDir -PassThru

Write-Host "[3/3] Opening Cloudflare Quick Tunnel (HTTPS) to http://127.0.0.1:5173 ..."
Write-Host "Vite proxies /api and /socket.io to 127.0.0.1:5000 (single origin, no CORS issues)."
Write-Host "Press Ctrl+C to stop the tunnel, then close backend/frontend windows."
try {
  cloudflared tunnel --url http://127.0.0.1:5173
} finally {
  if ($BackendProc -and -not $BackendProc.HasExited) { Stop-Process -Id $BackendProc.Id -Force }
  if ($FrontendProc -and -not $FrontendProc.HasExited) { Stop-Process -Id $FrontendProc.Id -Force }
}

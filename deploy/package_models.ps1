<#
.SYNOPSIS
  Package local trained models into a single compressed tarball + SHA-256 manifest for upload to the VM.
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File deploy\package_models.ps1
#>
$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$ModelsDir = Join-Path $RepoRoot "resources\models"
$OutDir = Join-Path $RepoRoot "deploy\dist"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$Required = @(
  "skills_vocab.json",
  "skills.faiss",
  "skills_meta.json",
  "role_requirements.json",
  "track_requirements.json",
  "jobs.faiss",
  "jobs_meta.parquet",
  "jobs_skills.parquet",
  "embedding_config.json",
  "emotion_cnn.tflite",
  "emotion_labels.json",
  "emotion_metrics.json",
  "crs_baseline.joblib",
  "crs_baseline_features.json"
)

foreach ($item in $Required) {
  $p = Join-Path $ModelsDir $item
  if (-not (Test-Path $p)) {
    throw "Missing required model asset: $p"
  }
}

$ArchivePath = Join-Path $OutDir "careergpt-models.tar.gz"
$ShaPath = Join-Path $OutDir "careergpt-models.sha256"

Write-Host "Creating $ArchivePath ..."
Push-Location $ModelsDir
try {
  # Exclude temporary or huge optional checkpoints if any; include whisper-base.en and vosk-model-small-en-in-0.4
  tar -czf $ArchivePath .
} finally {
  Pop-Location
}

$Hash = (Get-FileHash -Algorithm SHA256 $ArchivePath).Hash.ToLower()
"$Hash  careergpt-models.tar.gz" | Set-Content -Encoding ASCII $ShaPath
$SizeMB = [math]::Round((Get-Item $ArchivePath).Length / 1MB, 1)
Write-Host "Packaged $ArchivePath ($SizeMB MB), SHA-256: $Hash"
Write-Host "Next: scp deploy\dist\careergpt-models.tar.gz deploy\dist\careergpt-models.sha256 careergpt@<VM_IP>:/srv/careergpt/"

#!/usr/bin/env bash
# Verify and unpack careergpt-models.tar.gz into /srv/careergpt/models on the VM.
# Usage: bash deploy/fetch_models.sh [/srv/careergpt/careergpt-models.tar.gz]
set -euo pipefail

ARCHIVE="${1:-/srv/careergpt/careergpt-models.tar.gz}"
SHA_FILE="${ARCHIVE%.tar.gz}.sha256"
TARGET_DIR="/srv/careergpt/models"

if [ ! -f "${ARCHIVE}" ]; then
  echo "ERROR: Archive not found: ${ARCHIVE}" >&2
  exit 1
fi

if [ -f "${SHA_FILE}" ]; then
  echo "Verifying SHA-256 checksum..."
  (cd "$(dirname "${ARCHIVE}")" && sha256sum -c "$(basename "${SHA_FILE}")")
fi

mkdir -p "${TARGET_DIR}"
echo "Extracting models into ${TARGET_DIR}..."
tar -xzf "${ARCHIVE}" -C "${TARGET_DIR}"

echo "Verifying required model files..."
for f in \
  skills_vocab.json skills.faiss skills_meta.json \
  role_requirements.json track_requirements.json \
  jobs.faiss jobs_meta.parquet jobs_skills.parquet embedding_config.json \
  emotion_cnn.tflite emotion_labels.json emotion_metrics.json \
  crs_baseline.joblib crs_baseline_features.json
do
  if [ ! -f "${TARGET_DIR}/${f}" ]; then
    echo "ERROR: Missing model file after extraction: ${TARGET_DIR}/${f}" >&2
    exit 1
  fi
done

chmod -R a+rX "${TARGET_DIR}"
echo "Models ready in ${TARGET_DIR}."

#!/usr/bin/env bash
set -euo pipefail

MODELS_PATH="${MODELS_DIR:-/srv/careergpt/models}"

if [ ! -f "${MODELS_PATH}/skills.faiss" ] && [ -n "${MODELS_ARCHIVE_URL:-}" ]; then
  echo "[entrypoint] Models not found in ${MODELS_PATH}; downloading from MODELS_ARCHIVE_URL..."
  mkdir -p "${MODELS_PATH}"
  TMP_TAR="/tmp/careergpt-models.tar.gz"
  python -c "import os, urllib.request; urllib.request.urlretrieve(os.environ['MODELS_ARCHIVE_URL'], '${TMP_TAR}')"
  tar -xzf "${TMP_TAR}" -C "${MODELS_PATH}"
  rm -f "${TMP_TAR}"
  echo "[entrypoint] Models extracted to ${MODELS_PATH}."
fi

exec gunicorn -w 1 --threads 50 --timeout 120 --bind "0.0.0.0:${PORT:-8000}" wsgi:app

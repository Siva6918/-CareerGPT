#!/usr/bin/env bash
# Zero-guesswork deploy script on the VM.
# Usage: bash deploy/deploy.sh [branch_or_tag]
set -euo pipefail

APP_DIR="${APP_DIR:-/srv/careergpt/app}"
BRANCH="${1:-main}"
COMPOSE_FILE="${APP_DIR}/deploy/docker-compose.yml"
ENV_FILE="${APP_DIR}/.env.production"

cd "${APP_DIR}"

if [ ! -f "${ENV_FILE}" ]; then
  echo "ERROR: Missing ${ENV_FILE}. Copy .env.production.example and fill secrets first." >&2
  exit 1
fi

PREV_SHA="$(git rev-parse HEAD)"
echo "${PREV_SHA}" > "${APP_DIR}/.last_good_sha"

echo "[1/4] Pulling ${BRANCH}..."
git fetch origin
git checkout "${BRANCH}"
git pull --ff-only origin "${BRANCH}"

echo "[2/4] Building and starting containers..."
set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a
export ENV_FILE="${ENV_FILE}"
docker compose -f "${COMPOSE_FILE}" up -d --build --remove-orphans

echo "[3/4] Waiting for /api/health to report ok or warming..."
for i in $(seq 1 30); do
  if curl -fsS "https://${DOMAIN}/api/health" >/dev/null 2>&1 || curl -fsS "http://127.0.0.1/api/health" >/dev/null 2>&1; then
    echo "Health check succeeded on attempt ${i}."
    echo "[4/4] Deploy complete ($(git rev-parse --short HEAD))."
    exit 0
  fi
  sleep 3
done

echo "ERROR: Health check failed after deploy. Run: bash deploy/rollback.sh" >&2
exit 1

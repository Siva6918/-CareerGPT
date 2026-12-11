#!/usr/bin/env bash
# Roll back to the previous recorded commit SHA and rebuild.
set -euo pipefail

APP_DIR="${APP_DIR:-/srv/careergpt/app}"
COMPOSE_FILE="${APP_DIR}/deploy/docker-compose.yml"
ENV_FILE="${APP_DIR}/.env.production"

cd "${APP_DIR}"

if [ ! -f "${APP_DIR}/.last_good_sha" ]; then
  echo "ERROR: No .last_good_sha found." >&2
  exit 1
fi

TARGET_SHA="$(cat "${APP_DIR}/.last_good_sha")"
echo "Rolling back to ${TARGET_SHA}..."
git checkout "${TARGET_SHA}"

set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a
export ENV_FILE="${ENV_FILE}"
docker compose -f "${COMPOSE_FILE}" up -d --build --remove-orphans
echo "Rollback to ${TARGET_SHA} complete."

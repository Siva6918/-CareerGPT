#!/usr/bin/env bash
# Daily MongoDB Atlas backup via mongodump (7-day retention).
# Requires mongodb-database-tools installed or docker mongo image.
# Reads MONGODB_URI from /srv/careergpt/app/.env.production (never prints URI).
set -euo pipefail

APP_DIR="${APP_DIR:-/srv/careergpt/app}"
ENV_FILE="${APP_DIR}/.env.production"
BACKUP_DIR="${BACKUP_DIR:-/srv/careergpt/backups}"
STAMP="$(date -u +%Y%m%d_%H%M%S)"
OUT_ARCHIVE="${BACKUP_DIR}/careergpt_${STAMP}.archive.gz"

mkdir -p "${BACKUP_DIR}"
set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

if [ -z "${MONGODB_URI:-}" ]; then
  echo "ERROR: MONGODB_URI not set in ${ENV_FILE}" >&2
  exit 1
fi

if command -v mongodump >/dev/null 2>&1; then
  mongodump --uri="${MONGODB_URI}" --archive="${OUT_ARCHIVE}" --gzip --quiet
else
  docker run --rm -v "${BACKUP_DIR}:/backups" mongo:7 \
    mongodump --uri="${MONGODB_URI}" --archive="/backups/$(basename "${OUT_ARCHIVE}")" --gzip --quiet
fi

# Retain last 7 days
find "${BACKUP_DIR}" -name 'careergpt_*.archive.gz' -type f -mtime +7 -delete
echo "Backup written: ${OUT_ARCHIVE}"

# Restore test note:
#   mongorestore --uri="$MONGODB_URI" --nsInclude="careergpt_restore_test.*" --archive="$OUT_ARCHIVE" --gzip --dryRun

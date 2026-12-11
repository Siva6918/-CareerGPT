#!/usr/bin/env bash
# Update DuckDNS A record for your subdomain.
# Set DUCKDNS_SUBDOMAIN and DUCKDNS_TOKEN in /srv/careergpt/duckdns.env (chmod 600).
# Never print or log the token.
set -euo pipefail

ENV_FILE="${DUCKDNS_ENV_FILE:-/srv/careergpt/duckdns.env}"
if [ -f "${ENV_FILE}" ]; then
  set -a
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
  set +a
fi

if [ -z "${DUCKDNS_SUBDOMAIN:-}" ] || [ -z "${DUCKDNS_TOKEN:-}" ]; then
  echo "ERROR: Set DUCKDNS_SUBDOMAIN and DUCKDNS_TOKEN in ${ENV_FILE}" >&2
  exit 1
fi

RESP="$(curl -fsS "https://www.duckdns.org/update?domains=${DUCKDNS_SUBDOMAIN}&token=${DUCKDNS_TOKEN}&ip=")"
echo "DuckDNS update for ${DUCKDNS_SUBDOMAIN}: ${RESP}"

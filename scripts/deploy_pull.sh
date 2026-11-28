#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ "${DRY_RUN:-true}" != "true" || "${LIVE_TRANSACTIONS_ACKNOWLEDGED:-false}" == "true" ]]; then
  echo "Refusing deployment: live transaction mode is not allowed." >&2
  exit 1
fi

docker compose pull
docker compose up -d --build --remove-orphans
docker compose ps
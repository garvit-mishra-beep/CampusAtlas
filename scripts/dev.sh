#!/usr/bin/env bash
# Start the full local stack (Postgres+pgvector, Redis, MinIO, backend, frontend).
# Usage: scripts/dev.sh [up|down|logs]
set -euo pipefail

cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  echo "No .env found — copying from .env.example"
  cp .env.example .env
fi

case "${1:-up}" in
  up)   docker compose up --build ;;
  down) docker compose down ;;
  logs) docker compose logs -f ;;
  *)    echo "Usage: scripts/dev.sh [up|down|logs]"; exit 1 ;;
esac

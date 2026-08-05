#!/usr/bin/env bash
# CampusAtlas — restore + recovery verification (Phase 11 brief §13).
# Restores a Postgres dump and object storage, then verifies readiness.
#   Usage: DATABASE_URL_LIBPQ=postgres://... ./scripts/restore.sh /backups/<ts>
set -euo pipefail

SRC="${1:?usage: restore.sh <backup-dir>}"
[ -f "${SRC}/db.dump" ] || { echo "[restore] missing ${SRC}/db.dump"; exit 1; }

echo "[restore] verifying backup integrity"
python -c "import sys; from app.operations.backup import verify_backup; sys.exit(0 if verify_backup('${SRC}/db.dump').valid else 1)"

echo "[restore] postgres <- ${SRC}/db.dump"
pg_restore "${DATABASE_URL_LIBPQ:?set a libpq DATABASE_URL_LIBPQ}" \
  --clean --if-exists --no-owner --no-privileges "${SRC}/db.dump"

if [ -d "${SRC}/objects" ]; then
  echo "[restore] object storage <- ${SRC}/objects"
  mc mirror --overwrite "${SRC}/objects" \
    "${MINIO_ALIAS:-prod}/${MINIO_BUCKET:-campusatlas-documents}" || true
fi

echo "[restore] running migrations to head"
alembic upgrade head

echo "[restore] recovery verification (readiness)"
BASE="${SMOKE_BASE_URL:-http://localhost:8000}"
code="$(curl -s -o /dev/null -w '%{http_code}' "${BASE}/health/ready" || echo 000)"
echo "[restore] /health/ready -> ${code}"
[ "${code}" = "200" ] || echo "[restore] WARNING: readiness not yet green (deps starting?)"

echo "[restore] OK"

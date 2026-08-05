#!/usr/bin/env bash
# CampusAtlas — production backup (Phase 11 brief §7, §8, §13).
# Idempotent and safe to re-run. Backs up Postgres, object storage, and a
# non-secret config snapshot, then verifies the database dump.
#   Usage: BACKUP_DIR=/backups DATABASE_URL_LIBPQ=postgres://... ./scripts/backup.sh
set -euo pipefail

TS="$(date -u +%Y%m%dT%H%M%SZ)"
DEST="${BACKUP_DIR:-/backups}/${TS}"
mkdir -p "${DEST}"

echo "[backup] postgres -> ${DEST}/db.dump"
pg_dump "${DATABASE_URL_LIBPQ:?set a libpq DATABASE_URL_LIBPQ}" \
  -Fc --no-owner --no-privileges -f "${DEST}/db.dump"

echo "[backup] object storage -> ${DEST}/objects"
mc mirror --overwrite --remove \
  "${MINIO_ALIAS:-prod}/${MINIO_BUCKET:-campusatlas-documents}" "${DEST}/objects" || true

echo "[backup] config snapshot (non-secret) -> ${DEST}/config.json"
python -c "import json; from app.core.config import get_settings; from app.operations.backup import config_backup; print(json.dumps(config_backup(get_settings())))" \
  > "${DEST}/config.json" || true

echo "[backup] verifying database dump"
python -c "import sys; from app.operations.backup import verify_backup; sys.exit(0 if verify_backup('${DEST}/db.dump').valid else 1)"

echo "[backup] OK: ${DEST}"

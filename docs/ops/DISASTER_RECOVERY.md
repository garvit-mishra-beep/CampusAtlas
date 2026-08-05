# CampusAtlas — Disaster Recovery & Backup Guide (Phase 11 brief §13)

## Objectives

| Objective | Target |
|---|---|
| **RPO** (max data loss) | **15 minutes** |
| **RTO** (max downtime) | **60 minutes** |

Backups run at least every RPO (15 min) via `scripts/backup.sh` on a schedule
(cron / worker job). Command construction + verification live in
`app/operations/backup.py` (tested).

## What is backed up

1. **PostgreSQL** — `pg_dump -Fc` (compressed, restorable custom format), the
   system of record (documents, versions, chunks, embeddings, audit, eval runs).
2. **Object storage (MinIO)** — `mc mirror --overwrite --remove` of the documents
   bucket (original uploaded files).
3. **Configuration** — a **redacted** non-secret snapshot (`config_backup`); every
   secret-bearing field is stripped.

Each backup is timestamped (`/backups/<UTC>/`) and the DB dump is integrity-checked
(`verify_backup`: exists + non-empty + SHA-256).

## Backup

```
BACKUP_DIR=/backups DATABASE_URL_LIBPQ=postgres://user:pass@host:5432/db \
MINIO_ALIAS=prod MINIO_BUCKET=campusatlas-documents \
  ./scripts/backup.sh
```

## Restore & recovery verification

```
DATABASE_URL_LIBPQ=postgres://user:pass@host:5432/db \
  ./scripts/restore.sh /backups/<UTC>
```
Restore verifies dump integrity → `pg_restore --clean --if-exists` → re-mirror
objects → `alembic upgrade head` → probe `/health/ready`. A restore drill (restore
into a scratch DB + smoke test) is run at least quarterly; success = readiness
green within RTO.

## Failure scenarios

| Scenario | Recovery |
|---|---|
| Postgres data loss / corruption | restore latest dump into a fresh instance; RTO 60 min |
| Object storage loss | re-mirror from backup destination |
| Config drift | re-apply from the config snapshot + secret manager |
| Full region loss | stand up the stack in the DR region, restore DB + objects |

## Encryption & retention

Backups are encrypted at rest (destination-managed) and in transit (TLS). Secrets
are never in a backup. Retention: hourly (24h), daily (30d), monthly (12m) —
tune per compliance.

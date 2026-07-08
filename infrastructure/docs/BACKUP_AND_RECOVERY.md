# CampusAtlas V1 — Backup and Disaster Recovery

## Overview

This document defines backup procedures, recovery operations, and disaster recovery plans for CampusAtlas V1 production deployments.

## RTO and RPO Targets

| Metric | Target | Description |
|--------|--------|-------------|
| **RTO** (Recovery Time Objective) | **4 hours** | Maximum acceptable downtime |
| **RPO** (Recovery Point Objective) | **1 hour** | Maximum acceptable data loss |
| **Backup Window** | Off-peak hours | When backups are taken |
| **Retention Policy** | 30 days daily, 12 months monthly | How long backups are kept |

## Components Requiring Backup

| Component | Data | Backup Method | Frequency |
|-----------|------|---------------|-----------|
| PostgreSQL | User accounts, document metadata, audit logs, workflow state | `pg_dump` (custom format) | Hourly |
| Qdrant | Vector embeddings, search index | Qdrant snapshots API | Daily |
| Configuration | Environment files, compose files, nginx configs | File copy | On change |
| TLS Certificates | SSL/TLS certs and keys | File copy + external backup | On renewal |
| Uploaded Files | Raw document storage (`storage/uploads/`) | File copy | Daily |

## Backup Procedures

### Automated Backup (PowerShell Script)

The backup script `infrastructure/scripts/backup.ps1` orchestrates all backups:

```powershell
# Run a full backup
.\infrastructure\scripts\backup.ps1

# Specify custom backup directory
.\infrastructure\scripts\backup.ps1 -BackupDir "D:\backups"
```

The script creates a timestamped directory layout:

```
backups/
└── 20260707-143022/
    ├── postgres_20260707-143022.sql    # PostgreSQL custom-format dump
    ├── config/
    │   ├── backend.env
    │   ├── docker-compose.prod.yml
    │   └── nginx.conf
    └── qdrant/
        └── <collection-name>-<timestamp>.snapshot
```

### Scheduling Backups

#### Windows Task Scheduler

```powershell
# Create a scheduled task that runs hourly
$Action = New-ScheduledTaskAction -Execute "PowerShell.exe" `
  -Argument "-NoProfile -File D:\CampusAtlas\infrastructure\scripts\backup.ps1 -BackupDir D:\backups"

$Trigger = New-ScheduledTaskTrigger -RepetitionInterval (New-TimeSpan -Hours 1) `
  -At (Get-Date "00:00") -RepetitionDuration (New-TimeSpan -Days 365)

Register-ScheduledTask -TaskName "CampusAtlas-Backup" -Action $Action -Trigger $Trigger -RunLevel Highest
```

#### Linux Cron (if running on Linux)

```bash
# Hourly backup
0 * * * * cd /opt/campusatlas && ./infrastructure/scripts/backup.sh

# Daily snapshot retention
0 2 * * * cd /opt/campusatlas && ./infrastructure/scripts/backup.sh --daily
```

### Manual Backup Commands

#### PostgreSQL

```bash
# Custom format (compressed, supports parallel restore)
docker exec campusatlas-postgres pg_dump -U campusatlas -d campusatlas -Fc \
  -f /tmp/backup_$(date +%Y%m%d_%H%M%S).dump
docker cp campusatlas-postgres:/tmp/backup_*.dump ./backups/
docker exec campusatlas-postgres rm /tmp/backup_*.dump
```

#### Qdrant Snapshot

```bash
# List collections
docker exec campusatlas-qdrant curl -sf http://localhost:6333/collections

# Create snapshot for a collection
docker exec campusatlas-qdrant curl -sf -X POST \
  http://localhost:6333/collections/<collection-name>/snapshots

# Copy snapshot out
docker cp campusatlas-qdrant:/qdrant/snapshots/<snapshot-filename> ./backups/
```

#### Configuration Backup

```bash
cp infrastructure/env/backend.env backups/config/
cp infrastructure/docker-compose.prod.yml backups/config/
cp infrastructure/nginx/nginx.conf backups/config/
```

## Restore Procedures

### Full System Restore

```powershell
# 1. Restore from a specific backup
.\infrastructure\scripts\restore.ps1 -BackupTimestamp 20260707-143022
```

### Manual Restore Steps

#### 1. Stop all services

```bash
docker compose -f infrastructure/docker-compose.prod.yml down
```

#### 2. Restore PostgreSQL

```bash
# Copy dump into container
docker cp backups/20260707-143022/postgres_20260707-143022.dump \
  campusatlas-postgres:/tmp/restore.dump

# Kill active connections
docker exec campusatlas-postgres psql -U campusatlas -c \
  "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='campusatlas';"

# Drop and recreate database
docker exec campusatlas-postgres dropdb -U campusatlas --if-exists campusatlas
docker exec campusatlas-postgres createdb -U campusatlas campusatlas

# Restore from dump
docker exec campusatlas-postgres pg_restore -U campusatlas -d campusatlas \
  --clean --if-exists /tmp/restore.dump

# Clean up
docker exec campusatlas-postgres rm /tmp/restore.dump
```

#### 3. Rebuild Qdrant from snapshots (if available)

```bash
# Copy snapshot into Qdrant
docker cp backups/20260707-143022/qdrant/*.snapshot \
  campusatlas-qdrant:/qdrant/snapshots/

# Recover collection from snapshot (Qdrant v1.10+)
docker exec campusatlas-qdrant curl -X POST \
  http://localhost:6333/collections/<collection-name>/snapshots/recover \
  -H 'Content-Type: application/json' \
  -d '{"location": "/qdrant/snapshots/<snapshot-filename>"}'
```

If no Qdrant snapshot is available, **re-ingest all documents** from the PostgreSQL document registry:

```bash
# The backend will automatically re-index documents on startup if
# the qdrant index is empty. Alternatively, trigger re-indexing
# via the admin API for each document.
```

#### 4. Restore configuration files

```bash
cp backups/20260707-143022/config/* infrastructure/env/
cp backups/20260707-143022/config/nginx.conf infrastructure/nginx/
```

#### 5. Restart services

```bash
docker compose -f infrastructure/docker-compose.prod.yml up -d
```

### Point-in-Time Recovery (PostgreSQL)

PostgreSQL can perform point-in-time recovery if WAL archiving is configured:

```bash
# 1. Ensure WAL archiving is enabled
# 2. Restore base backup
# 3. Create recovery.conf with recovery_target_time
# 4. Start PostgreSQL
```

This requires additional PostgreSQL configuration and is **not yet implemented**.

## Disaster Recovery Scenarios

### Scenario 1: Container Crash (Single Service)

**Impact:** Service unavailable for seconds to minutes
**RTO:** Automatic (Docker restart policy)
**Action:** `docker compose restart <service>`

### Scenario 2: Host Failure

**Impact:** Complete outage
**RTO:** 2-4 hours (depends on backup availability)
**Action:**
1. Provision new host
2. Install Docker and pull images
3. Restore latest backup
4. Start services

### Scenario 3: Data Corruption

**Impact:** Incorrect query results or service errors
**RTO:** 1-2 hours
**Action:**
1. Identify the corrupted component
2. Restore from the most recent clean backup
3. If Qdrant is corrupted, re-index from PostgreSQL document registry

### Scenario 4: Security Breach (Credential Rotation)

**Impact:** Potential unauthorized access
**RTO:** 30 minutes
**Action:**
1. Rotate all passwords and secrets
2. Restart all services
3. Invalidate all JWT tokens (change JWT_SECRET)
4. Force all users to re-authenticate

### Scenario 5: Regional Outage / Disaster

**Impact:** Total loss of primary deployment site
**RTO:** 24 hours
**RPO:** 1 hour
**Action:**
1. Activate secondary region/host
2. Restore from off-site backup
3. Update DNS to point to new host
4. Verify all services operational

## Backup Verification

### Automated Verification

```powershell
# Verify backup integrity (add to backup script)
.\infrastructure\scripts\verify_backup.ps1 -BackupTimestamp 20260707-143022
```

### Verification Steps

1. **PostgreSQL dump verification:**
   ```bash
   docker exec campusatlas-postgres pg_restore -l /tmp/restore.dump | head -20
   ```

2. **Qdrant snapshot verification:**
   ```bash
   docker exec campusatlas-qdrant curl -sf http://localhost:6333/collections
   ```

3. **Application smoke test after restore:**
   ```bash
   curl -f http://localhost/health
   curl -f http://localhost/health/ready
   ```

## Backup Storage

### Recommendations

| Location | Purpose | Retention |
|----------|---------|-----------|
| Local disk (`/var/backups/`) | Quick recovery | 7 days |
| Network-attached storage (NAS) | On-site backup | 30 days |
| Cloud storage (S3, Azure Blob) | Off-site DR | 12 months |

### Off-site Backup Transfer

```bash
# Sync backups to S3 (requires aws-cli in container)
aws s3 sync ./backups/ s3://campusatlas-backups/ --storage-class STANDARD_IA
```

## Recovery Testing Schedule

| Test Type | Frequency | Scope |
|-----------|-----------|-------|
| Backup integrity check | Daily | Verify backup files are readable |
| Single-service restore | Weekly | Restore PostgreSQL from backup |
| Full system restore | Monthly | Restore entire stack from backup |
| Disaster recovery drill | Quarterly | Full DR scenario with failover |

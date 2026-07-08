# =============================================================================
# CampusAtlas V1 — Restore Script (Windows / PowerShell)
# =============================================================================
# Restores a previous backup from a timestamped directory.
#
# Usage:
#   .\infrastructure\scripts\restore.ps1 -BackupTimestamp 20260707-143022
# =============================================================================

param(
    [Parameter(Mandatory = $true)]
    [string]$BackupTimestamp,

    [string]$BackupDir = ".\backups",
    [string]$PostgresUser = "campusatlas",
    [string]$PostgresDB = "campusatlas"
)

$BackupPath = Join-Path $BackupDir $BackupTimestamp
$ErrorActionPreference = "Stop"

if (-not (Test-Path $BackupPath)) {
    Write-Error "Backup not found: $BackupPath"
    exit 1
}

Write-Host "[INFO]  Restoring from: $BackupPath"

# ==================== 1. Restore PostgreSQL ====================
$PgDumpFile = Get-ChildItem -Path $BackupPath -Filter "postgres_*.sql" | Select-Object -First 1
if ($PgDumpFile) {
    Write-Host "[INFO]  Restoring PostgreSQL..."
    $PgContainer = "campusatlas-postgres"

    # Copy dump into container
    docker cp $PgDumpFile.FullName "$($PgContainer):/tmp/restore.dump"

    # Drop and recreate the database, then restore
    docker exec $PgContainer psql -U $PostgresUser -c "SELECT pg_terminate_backend(pg_stat_activity.pid) FROM pg_stat_activity WHERE pg_stat_activity.datname = '$PostgresDB' AND pid <> pg_backend_pid();"
    docker exec $PgContainer dropdb -U $PostgresUser --if-exists $PostgresDB
    docker exec $PgContainer createdb -U $PostgresUser $PostgresDB
    docker exec $PgContainer pg_restore -U $PostgresUser -d $PostgresDB --clean --if-exists /tmp/restore.dump
    docker exec $PgContainer rm /tmp/restore.dump
    Write-Host "[OK]    PostgreSQL restored"
}
else {
    Write-Warning "[WARN]  No PostgreSQL dump found"
}

# ==================== 2. Restore Configuration ====================
$ConfigBackup = Join-Path $BackupPath "config"
if (Test-Path $ConfigBackup) {
    Write-Host "[INFO]  Restoring configuration files..."
    Copy-Item -Path "$ConfigBackup\*" -Destination "..\infrastructure\" -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host "[OK]    Configuration restored"
}

# ==================== 3. Restart Services ====================
Write-Host "[INFO]  Restarting services to apply restored data..."
docker compose -f ..\infrastructure\docker-compose.prod.yml restart backend worker
Write-Host "[OK]    Services restarted"

Write-Host "=" * 60
Write-Host "[DONE]  Restore completed from: $BackupTimestamp"
Write-Host "=" * 60

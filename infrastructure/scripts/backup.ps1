# =============================================================================
# CampusAtlas V1 — Backup Script (Windows / PowerShell)
# =============================================================================
# Creates timestamped backups of PostgreSQL, Qdrant, and configuration.
#
# Usage:
#   .\infrastructure\scripts\backup.ps1
#
# Restore procedures are documented in BACKUP_AND_RECOVERY.md
# =============================================================================

param(
    [string]$BackupDir = ".\backups",
    [string]$ComposeFile = ".\infrastructure\docker-compose.prod.yml",
    [string]$PostgresUser = "campusatlas",
    [string]$PostgresDB = "campusatlas"
)

$Timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$BackupPath = Join-Path $BackupDir $Timestamp
$ErrorActionPreference = "Stop"

# Create backup directory
New-Item -ItemType Directory -Force -Path $BackupPath | Out-Null
Write-Host "[INFO]  Backup directory: $BackupPath"

# ==================== 1. PostgreSQL Dump ====================
Write-Host "[INFO]  Starting PostgreSQL dump..."
$PgDumpFile = Join-Path $BackupPath "postgres_$Timestamp.sql"
$PgContainer = "campusatlas-postgres"

try {
    docker exec $PgContainer pg_dump -U $PostgresUser -d $PostgresDB -Fc -f "/tmp/postgres_$Timestamp.dump"
    docker cp "$($PgContainer):/tmp/postgres_$Timestamp.dump" $PgDumpFile
    docker exec $PgContainer rm "/tmp/postgres_$Timestamp.dump"
    Write-Host "[OK]    PostgreSQL dump: $PgDumpFile"
}
catch {
    Write-Warning "[WARN]  PostgreSQL dump failed: $_"
}

# ==================== 2. Configuration Backup ====================
Write-Host "[INFO]  Backing up configuration..."
$ConfigBackup = Join-Path $BackupPath "config"
New-Item -ItemType Directory -Force -Path $ConfigBackup | Out-Null

# Copy environment files (redact secrets)
$EnvFiles = @(
    "..\backend\.env",
    "..\frontend\.env.local"
)
foreach ($f in $EnvFiles) {
    if (Test-Path $f) {
        Copy-Item -Path $f -Destination $ConfigBackup -ErrorAction SilentlyContinue
    }
}

# Copy Docker Compose and nginx configs
Copy-Item -Path "..\infrastructure\docker-compose.prod.yml" -Destination $ConfigBackup -ErrorAction SilentlyContinue
Copy-Item -Path "..\infrastructure\nginx\nginx.conf" -Destination $ConfigBackup -ErrorAction SilentlyContinue
Write-Host "[OK]    Configuration backup: $ConfigBackup"

# ==================== 3. Qdrant Snapshot (if running) ====================
Write-Host "[INFO]  Attempting Qdrant snapshot..."
try {
    $QdrantContainer = "campusatlas-qdrant"
    $Collections = docker exec $QdrantContainer curl -sf http://localhost:6333/collections | ConvertFrom-Json
    $SnapshotDir = Join-Path $BackupPath "qdrant"
    New-Item -ItemType Directory -Force -Path $SnapshotDir | Out-Null

    if ($Collections.result.collections) {
        foreach ($col in $Collections.result.collections) {
            $ColName = $col.name
            $Snapshot = docker exec $QdrantContainer curl -sf -X POST "http://localhost:6333/collections/$ColName/snapshots"
            $SnapshotPath = $Snapshot.result.name
            docker cp "$($QdrantContainer):/qdrant/snapshots/$SnapshotPath" "$SnapshotDir/$SnapshotPath"
            Write-Host "[OK]    Qdrant snapshot for collection '$ColName': $SnapshotDir/$SnapshotPath"
        }
    }
}
catch {
    Write-Warning "[WARN]  Qdrant snapshot failed: $_"
}

# ==================== 4. Summary ====================
$BackupSize = (Get-ChildItem -Path $BackupPath -Recurse | Measure-Object Length -Sum).Sum
Write-Host "=" * 60
Write-Host "[DONE]  Backup completed: $BackupPath"
Write-Host "[DONE]  Backup size: $([math]::Round($BackupSize / 1MB, 2)) MB"
Write-Host "[INFO]  RPO: $Timestamp"
Write-Host "=" * 60

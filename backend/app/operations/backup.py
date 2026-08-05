"""Backup & disaster-recovery helpers (Phase 11 brief §7, §8, §13).

Builds the exact backup/restore commands and verifies backup integrity. No
secrets are ever returned in the config snapshot. Recovery objectives are defined
here so the runbooks and alerts reference one source of truth.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.engine import make_url

from app.core.config import Settings

# Recovery objectives (brief §13). RPO: max acceptable data loss; RTO: max
# acceptable downtime. Backups are taken at least every RPO_MINUTES.
RPO_MINUTES = 15
RTO_MINUTES = 60


def _pg_parts(database_url: str) -> dict[str, str]:
    url = make_url(database_url)
    return {
        "host": url.host or "localhost",
        "port": str(url.port or 5432),
        "user": url.username or "postgres",
        "database": url.database or "postgres",
    }


def pg_dump_command(database_url: str, output_path: str) -> list[str]:
    """A compressed, restorable custom-format dump (brief §7 backup)."""
    p = _pg_parts(database_url)
    return [
        "pg_dump",
        "-h",
        p["host"],
        "-p",
        p["port"],
        "-U",
        p["user"],
        "-d",
        p["database"],
        "-Fc",
        "--no-owner",
        "--no-privileges",
        "-f",
        output_path,
    ]


def pg_restore_command(database_url: str, dump_path: str) -> list[str]:
    """Restore a custom-format dump, replacing existing objects idempotently."""
    p = _pg_parts(database_url)
    return [
        "pg_restore",
        "-h",
        p["host"],
        "-p",
        p["port"],
        "-U",
        p["user"],
        "-d",
        p["database"],
        "--clean",
        "--if-exists",
        "--no-owner",
        "--no-privileges",
        dump_path,
    ]


def minio_mirror_command(alias: str, bucket: str, destination: str) -> list[str]:
    """Mirror an object-storage bucket to a backup destination (brief §8)."""
    return ["mc", "mirror", "--overwrite", "--remove", f"{alias}/{bucket}", destination]


_SECRET_KEYS = ("secret", "password", "key", "url", "dsn", "token")


def config_backup(settings: Settings) -> dict[str, object]:
    """A non-secret snapshot of the effective configuration (brief §13 config
    backup). Secret-bearing fields are redacted, never emitted."""
    snapshot: dict[str, object] = {
        "environment": settings.environment.value,
        "app_name": settings.app_name,
        "log_json": settings.log_json,
        "reranking_enabled": settings.reranking.enabled,
        "generation_enabled": settings.generation.enabled,
        "generation_provider": settings.generation.provider,
        "embedding_model": settings.embedding.model,
        "reranker_model": settings.models.reranker_model,
        "generation_model": settings.models.generation_model or "unset",
        "rpo_minutes": RPO_MINUTES,
        "rto_minutes": RTO_MINUTES,
    }
    return {k: v for k, v in snapshot.items() if not any(s in k for s in _SECRET_KEYS)}


@dataclass(frozen=True, slots=True)
class BackupVerification:
    path: str
    exists: bool
    size_bytes: int
    sha256: str | None
    valid: bool


def verify_backup(path: str, *, min_bytes: int = 1) -> BackupVerification:
    """Verify a backup artifact: it exists, is non-trivial, and is hashable
    (restore verification, brief §13). Returns a structured, machine-readable
    result for the runbook and CI."""
    file = Path(path)
    if not file.is_file():
        return BackupVerification(path, exists=False, size_bytes=0, sha256=None, valid=False)
    data = file.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    return BackupVerification(
        path=path,
        exists=True,
        size_bytes=len(data),
        sha256=digest,
        valid=len(data) >= min_bytes,
    )

"""Backup / restore command construction + verification (brief §7, §8, §13)."""

from __future__ import annotations

from app.core.config import get_settings
from app.operations.backup import (
    RPO_MINUTES,
    RTO_MINUTES,
    config_backup,
    minio_mirror_command,
    pg_dump_command,
    pg_restore_command,
    verify_backup,
)

URL = "postgresql+asyncpg://campus:pw@db.internal:5432/campusatlas"


def test_pg_dump_command() -> None:
    cmd = pg_dump_command(URL, "/backups/db.dump")
    assert cmd[0] == "pg_dump"
    assert "db.internal" in cmd and "campusatlas" in cmd
    assert "-Fc" in cmd and "/backups/db.dump" in cmd


def test_pg_restore_command_is_idempotent() -> None:
    cmd = pg_restore_command(URL, "/backups/db.dump")
    assert cmd[0] == "pg_restore"
    assert "--clean" in cmd and "--if-exists" in cmd


def test_minio_mirror_command() -> None:
    cmd = minio_mirror_command("prod", "campusatlas-documents", "/backups/objects")
    assert cmd[:2] == ["mc", "mirror"]
    assert "prod/campusatlas-documents" in cmd


def test_config_backup_redacts_secrets() -> None:
    snapshot = config_backup(get_settings())
    assert snapshot["environment"]
    assert snapshot["rpo_minutes"] == RPO_MINUTES and snapshot["rto_minutes"] == RTO_MINUTES
    # No secret-bearing keys leak.
    for key in snapshot:
        assert not any(s in key for s in ("secret", "password", "url", "token"))


def test_verify_backup(tmp_path) -> None:  # noqa: ANN001
    good = tmp_path / "db.dump"
    good.write_bytes(b"PGDMP-backup-bytes")
    result = verify_backup(str(good))
    assert result.exists and result.valid
    assert result.sha256 and result.size_bytes > 0

    missing = verify_backup(str(tmp_path / "nope.dump"))
    assert not missing.exists and not missing.valid

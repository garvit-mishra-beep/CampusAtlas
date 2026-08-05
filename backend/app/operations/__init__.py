"""Operational tooling (Phase 11) — backup/restore/DR helpers.

Pure command construction + verification (no execution): the functions build the
exact `pg_dump` / `pg_restore` / `mc` command lines and verify backup integrity,
so the shell scripts and runbooks stay thin and the logic is testable. Executing
them is the operator's job (via `scripts/backup.sh` / `scripts/restore.sh`).
"""

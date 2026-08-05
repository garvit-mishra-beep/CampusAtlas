# CampusAtlas — Release Playbook (Phase 11 brief §14)

## Versioning

Semantic versioning (`vMAJOR.MINOR.PATCH`), tagged in Git. The image embeds
`BUILD_SHA` + `BUILD_TIME` (see `GET /build`). Immutable image tags — a release is
a specific tag, never "latest" in production.

## Release checklist

- [ ] All CI quality gates green: **ruff, black, mypy, pytest, coverage ≥ 95%**.
- [ ] Phase 9 **evaluation gate** green (governance 100%, hallucination 0%,
      citation 100%, no regression) — rule #8.
- [ ] Security scan reviewed (pip-audit / bandit / Trivy); accepted risks recorded
      in `docs/benchmarks/phase11_infrastructure_report.md`.
- [ ] SBOM generated and archived.
- [ ] Migrations reviewed and proven reversible (`upgrade → downgrade → upgrade`).
- [ ] Production config validated (no insecure defaults; secrets present).
- [ ] Rollback target (previous image tag) identified.

## Deployment checklist

- [ ] Announce maintenance window (if any).
- [ ] Take a fresh backup (`scripts/backup.sh`).
- [ ] Deploy the new tag (`IMAGE_TAG=vX.Y.Z docker compose ... up -d`) with manual
      approval in the protected environment.
- [ ] Migrations apply automatically; confirm success in logs.
- [ ] Smoke test (`scripts/smoke_test.sh`) — must pass before promotion.
- [ ] Watch `/observability/alerts` and error rate for 15 min.

## Migration checklist

- [ ] Migration is reversible and idempotent.
- [ ] Backward-compatible with the currently-running version (rolling deploy).
- [ ] No destructive change without a backup + a tested down-path.

## Rollback procedure (target < 5 min, rule #6)

1. Redeploy the previous immutable image tag:
   `IMAGE_TAG=<previous> docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d`.
2. If a migration must be reverted: `alembic downgrade <previous_revision>` (only if
   the down-path was tested; otherwise restore from backup).
3. Smoke test + confirm `/health/ready` green.
4. File an incident and postmortem.

## Release notes

Generated automatically from merged PRs/commits on tag push
(`.github/workflows/deploy.yml` → `release` job).

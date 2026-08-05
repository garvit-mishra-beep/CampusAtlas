# ADR-013: Production Infrastructure, Security & Deployment

**Status:** Accepted
**Related:** ADR-012 (observability), ADR-011 (evaluation gates), Phase 1 Dockerfile/CI

## Context

Phase 11 makes CampusAtlas production-deployable: secure by default, resilient,
reproducible, and operable — **without changing the AI backend** (rule #1) and
**without reducing any existing protection** (rule #2). The pipeline (retrieval →
generation → evaluation → observability) is frozen; this phase is infrastructure,
security hardening, and operational tooling around it.

## Decision

### Secure by default, validated at startup (rule #4)

Security settings default to strict values: deny-by-default CORS, strict CSP,
HSTS, `nosniff`/`DENY` frame policy, a request-body ceiling, and per-route rate
limits — all env-driven. `production_config_problems` runs in `create_app` and
**fails startup** in production on insecure config (debug on, default/weak
`AUTH_SECRET`, wildcard CORS, default MinIO/DB creds, insecure MinIO). Dev/test are
exempt so local work is frictionless.

### Layered request security

The app enforces security headers, body-size limits, and per-route rate limits
(API/generation/upload/evaluation/admin) via middleware; the Caddy reverse proxy
adds TLS 1.3 + HTTP/2 + HSTS + compression + edge body limits. Rate limiting is
in-memory per-instance and **fails open** (a limiter error never takes the API
down); a Redis-backed distributed limiter is a documented future enhancement.

### Secrets are external (rule #5)

No secret is committed. `AUTH_SECRET`, DB/Redis/MinIO creds, and the LLM API key
are injected from the environment / a secret manager, validated at startup, and
never logged (Phase 10 already forbids logging secrets). Rotation = replace the
env value and restart (immutable deploy). The config-backup snapshot redacts every
secret-bearing field.

### Reproducible, immutable, rollback-capable deploys (rules #3, #6)

Multi-stage, non-root, pinned, read-only-rootfs containers with health checks,
resource limits, and graceful shutdown (`stop_grace_period` ≥ 30s). The production
compose stack scales the API/worker horizontally (replicas). Rollback = redeploy
the previous immutable image tag; migrations are reversible (CI proves
`upgrade → downgrade → upgrade`).

### CI/CD gates before deploy (rules #7, #8, #9)

`gate → security scan → SBOM → build/scan → deploy (manual approval) → smoke →
release`. The pipeline stops on any gate failure; coverage gate is **95%**; deploy
requires a protected-environment approval; every release passes the Phase 9
evaluation gates and is diagnosable via Phase 10 observability.

### Backup & DR (brief §13)

`pg_dump` (custom format) + `mc mirror` + a redacted config snapshot, verified by
`verify_backup`. **RPO 15 min, RTO 60 min.** Restore runs `pg_restore --clean`,
re-mirrors objects, migrates to head, and verifies readiness.

## Documented deviations

| # | Deviation | Resolution |
|---|---|---|
| D1 | Reverse proxy choice | **Caddy** (auto-ACME TLS, HTTP/2, HSTS, OCSP stapling, streaming) — least-config way to satisfy §3/§4 with no insecure defaults. nginx is equivalent and swappable. |
| D2 | Rate limiter scope | In-memory per-instance (fail-open); distributed Redis limiter deferred. Adequate per-pod; documented. |
| D3 | CSRF | The API is token/header-authenticated (no cookie-based session yet), so CSRF is not applicable; secure-cookie + CSRF guidance is documented for when session auth lands. |
| D4 | Host CPU/mem metrics | Require `psutil` (not a dep); container/host metrics come from the runtime (cgroups) + `/status`. |
| D5 | Deploy/DR execution | Compose files, Caddyfile, CI/CD, and scripts are provided; the actual cluster (Kubernetes/Terraform) is Phase 12+ (constraints forbid it here). |

## Consequences

* CampusAtlas deploys via `docker compose -f docker-compose.yml -f
  docker-compose.prod.yml up -d` behind Caddy, with startup config validation,
  hardened headers, rate limits, backups, and a gated CI/CD pipeline.
* The AI backend is untouched; infrastructure supports enterprise deployment
  without architectural change (rule #10).
* Revisit for Kubernetes manifests, a distributed rate limiter, and secret-manager
  integrations (Vault/cloud KMS) in the infrastructure/operations phases.

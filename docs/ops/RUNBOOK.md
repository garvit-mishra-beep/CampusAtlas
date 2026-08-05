# CampusAtlas — Production Runbook & Operations Manual (Phase 11)

Covers: Production Runbook · Deployment Guide · Operations Manual · Incident
Response · Troubleshooting. (Disaster recovery/backup: `DISASTER_RECOVERY.md`;
releases: `RELEASE_PLAYBOOK.md`.)

## 1. Architecture (production)

```
Internet → Caddy (TLS 1.3, HTTP/2, HSTS, gzip) → CampusAtlas API (N replicas)
                                                → Workers (ARQ, N replicas)
API/Workers → PostgreSQL 16 + pgvector · Redis 7 · MinIO · LLM provider (optional)
```
API and workers are stateless and horizontally scalable (`API_REPLICAS`,
`WORKER_REPLICAS`). State lives only in Postgres/Redis/MinIO.

## 2. Deployment guide

Prereqs: Docker + Compose; a domain (`CADDY_DOMAIN`, `CADDY_ACME_EMAIL`);
secrets set in the environment / secret manager (never in Git).

```
# 1. Provide secrets (env or secret manager): AUTH_SECRET (>=32 chars),
#    POSTGRES_USER/PASSWORD, MINIO_ACCESS_KEY/SECRET_KEY, GENERATION_API_KEY, ...
# 2. Set production config: APP_ENV=production, MINIO_SECURE=true, SECURITY_CORS_ORIGINS=...
# 3. Deploy:
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
# 4. Smoke test:
bash scripts/smoke_test.sh https://<domain>
```
Startup **fails fast** if production config is insecure (see §5). Migrations run
automatically (`alembic upgrade head` in the container CMD).

## 3. Health & status (brief §19)

| Endpoint | Purpose |
|---|---|
| `GET /health/live` | liveness (process up) |
| `GET /health/startup` | startup complete |
| `GET /health/ready` | dependencies reachable (503 if any down) |
| `GET /version` · `/build` | version / git SHA / build time |
| `GET /status` | build + uptime + readiness summary |
| `GET /metrics` | Prometheus scrape |

## 4. Observability (diagnose without reproducing — rule #9)

Every request carries `X-Request-ID` + `X-Trace-ID` (echoed on the response and on
every log line). Admin views: `GET /api/v1/observability/{metrics,traces,alerts,
performance}`. Firing alerts (governance/hallucination/citation/latency/error/
queue/dependency) come from `/observability/alerts`.

## 5. Configuration & secrets (brief §5, §6)

- Config is env-driven (Twelve-Factor); grouped Pydantic settings validate types.
- Production is validated at startup (`production_config_problems`): debug off,
  JSON logs, strong non-default `AUTH_SECRET`, no wildcard CORS, non-default
  MinIO/DB creds, `MINIO_SECURE=true`.
- Secrets are external and never logged; rotation = replace + restart.

## 6. Rate limiting & security (brief §10, §12)

Per-route limits (API/generation/upload/evaluation/admin) via `RATE_LIMIT_*`.
Hardening headers (CSP, HSTS, X-Frame-Options, nosniff, Referrer/Permissions
Policy) on every response; request-body ceiling; deny-by-default CORS.

## 7. Incident response

1. **Detect** — alert fires (`/observability/alerts`) or readiness flips to 503.
2. **Triage** — severity from the alert; check `/status` and `/observability/metrics`.
3. **Locate** — pull the trace by `X-Trace-ID` (`/observability/traces`); logs are
   correlated by request/trace id.
4. **Mitigate** — scale out (`API_REPLICAS`), roll back the image tag
   (`RELEASE_PLAYBOOK.md`), or fail over the dependency.
5. **Recover** — verify `/health/ready` green + smoke test.
6. **Postmortem** — governance/hallucination/citation incidents are always P1.

## 8. Troubleshooting

| Symptom | Check | Action |
|---|---|---|
| Startup crash "Insecure production configuration" | the message lists each problem | fix the named env var(s) |
| `/health/ready` 503 | `/status` components | restart/repair the failing dependency |
| 429s | `/observability/metrics` request rate | raise `RATE_LIMIT_*` or scale out |
| Generation 503 | `GENERATION_ENABLED`, provider health | enable/configure provider |
| Slow endpoint | `/observability/performance` | inspect slowest stage/SQL |
| Governance/hallucination alert | `/observability/alerts` | **P1** — halt promotion, investigate |

## 9. Scaling

Stateless API/worker → increase replicas. Tune DB pool (`DB_POOL_SIZE`,
`DB_MAX_OVERFLOW`) and Redis `maxmemory`. LLM/reranker run in the API path; scale
API replicas for generation throughput.

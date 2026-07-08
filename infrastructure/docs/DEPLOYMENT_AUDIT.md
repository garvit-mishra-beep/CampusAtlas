# CampusAtlas V1 — Production Deployment Audit

**Date:** 2026-07-07
**Auditor:** Principal Platform Engineer

## 1. Executive Summary

CampusAtlas V1 has been developed on a foundation of solid architectural choices (FastAPI, Next.js, PostgreSQL, Qdrant, Temporal) but **lacks all production deployment infrastructure**. The repository contains only a minimal development Docker Compose (infrastructure services only), a development-stage backend Dockerfile, and no CI/CD, reverse proxy, or secret management.

The deployment audit identifies **12 critical gaps** that must be addressed before production deployment.

## 2. Architecture Overview

```
Internet
    │
    ▼
[Nginx Reverse Proxy]  ←  Port 80/443
    │
    ├──► Frontend (Next.js)  :3000
    │         │
    │         └──► API Proxy (/api/* → Backend)
    │
    └──► Backend (FastAPI)   :8000
              │
              ├──► PostgreSQL :5432
              ├──► Redis     :6379
              ├──► Qdrant    :6333
              └──► Temporal  :7233
                        │
                        └──► Worker (Temporal)
```

## 3. Gap Analysis

| # | Category | Gap | Severity | Impact |
|---|----------|-----|----------|--------|
| 1 | **Docker Compose** | No application services defined (backend, frontend, worker) | **Critical** | Cannot deploy the application as a stack |
| 2 | **Backend Dockerfile** | Single stage, installs dev deps, uses `--reload`, no healthcheck | **Critical** | Bloated image, not production-safe |
| 3 | **Frontend Dockerfile** | Requires `output: "standalone"` but next.config.ts doesn't set it | **Critical** | Docker build fails |
| 4 | **Reverse Proxy** | No nginx, Caddy, or any proxy configuration | **Critical** | No TLS termination, no rate limiting, no caching |
| 5 | **Secrets** | Hardcoded credentials in docker-compose, weak JWT_SECRET in .env | **Critical** | Credential exposure |
| 6 | **Data Persistence** | No Docker volumes defined for any service | **High** | All data lost on container restart |
| 7 | **Networking** | All services on a single `backend` network, no network isolation | **High** | No DMZ boundary between web-facing and internal services |
| 8 | **Health Checks** | No Docker HEALTHCHECK on any service | **High** | No automatic recovery of unhealthy services |
| 9 | **CI/CD** | No pipeline (empty `.github/workflows/`) | **High** | Manual deployment only |
| 10 | **Worker** | Backend `worker.py` not containerized, no Dockerfile | **High** | Ingestion workflows require manual worker startup |
| 11 | **Startup Scripts** | No entrypoint scripts, no init containers, no migration automation | **Medium** | DB migrations must be run manually |
| 12 | **Monitoring** | No Sentry/error tracking, no structured alerting | **Medium** | Silent failures in production |

## 4. Risk Assessment

### Single Points of Failure

1. **PostgreSQL** — Single instance, no replication configured
2. **Qdrant** — Single node, no cluster mode
3. **Temporal** — Single instance, no high-availability mode
4. **Backend API** — Single container, no horizontal scaling configuration
5. **Nginx** — Single reverse proxy, no failover

### Recovery Without Backups

- Container restart → all data lost (no volumes)
- Host failure → total data loss
- Corrupt Qdrant index → full re-ingestion required
- Lost JWT_SECRET → all tokens invalidated, users must re-login

## 5. Production Requirements

### Minimum Viable Production
- [x] Multi-stage backend Dockerfile (no dev deps, no --reload)
- [x] Frontend Dockerfile fixed (standalone output)
- [x] Full docker-compose.yml with all services
- [x] Persistent volumes for all stateful services
- [x] Named networks with isolation (frontend ↔ backend)
- [x] HEALTHCHECK on every service
- [x] Nginx reverse proxy with TLS termination
- [x] Environment variable templates (no hardcoded secrets)
- [x] Rate limiting on auth and API endpoints
- [x] Security headers
- [x] Logging configuration (log rotation, structured format)

### Recommended
- [ ] CI/CD pipeline (GitHub Actions)
- [ ] Sentry/error tracking integration
- [ ] Database connection pooling (PgBouncer)
- [ ] Read replica for PostgreSQL
- [ ] Qdrant cluster mode
- [ ] Temporal High Availability
- [ ] CDN for static assets
- [ ] WAF (Web Application Firewall)
- [ ] DDoS protection
- [ ] Audit logging to external SIEM

## 6. Dependency Map

```
Service        Depends On                    Depended By
───────        ──────────                    ──────────
PostgreSQL     —                             Backend, Temporal
Redis          —                             Backend
Qdrant         —                             Backend, Worker
Temporal       PostgreSQL                    Backend, Worker
Backend        PostgreSQL, Redis, Qdrant, Temporal    Nginx, Frontend
Worker         PostgreSQL, Qdrant, Temporal           —
Frontend       Backend                       Nginx
Nginx          Frontend, Backend             Internet
```

## 7. Resource Estimates

| Service     | CPU    | Memory  | Storage     | Notes |
|-------------|--------|---------|-------------|-------|
| PostgreSQL  | 2 vCPU | 4 GB    | 50 GB SSD   | Scales with document count |
| Redis       | 1 vCPU | 2 GB    | 10 GB       | Cache only |
| Qdrant      | 2 vCPU | 4 GB    | 50 GB SSD   | Scales with vector count |
| Temporal    | 1 vCPU | 2 GB    | 10 GB       | Workflow state |
| Backend     | 2 vCPU | 4 GB    | 10 GB       | Stateless, can scale horizontally |
| Worker      | 2 vCPU | 4 GB    | 10 GB       | CPU-bound (embedding + parsing) |
| Frontend    | 1 vCPU | 1 GB    | 1 GB        | Stateless SSR |
| Nginx       | 1 vCPU | 512 MB  | 1 GB        | Static caching |

**Total minimum:** ~12 vCPU, ~22 GB RAM, ~140 GB storage

## 8. Security Surface

| Endpoint                | Method | Auth Required | Rate Limited | Notes |
|-------------------------|--------|---------------|--------------|-------|
| `/health`               | GET    | No            | No           | Liveness probe |
| `/health/live`          | GET    | No            | No           | Kubernetes liveness |
| `/health/ready`         | GET    | No            | No           | Readiness (all deps) |
| `/auth/login`           | POST   | No            | **5/m**      | Credential brute-force |
| `/auth/me`              | GET    | JWT           | 100/s        | User info |
| `/query`                | POST   | JWT           | 100/s        | Main query API |
| `/query/stream`         | POST   | JWT           | 20/s         | SSE streaming |
| `/admin/*`              | *      | JWT + Admin   | 100/s        | Admin panel |
| `/documents/upload`     | POST   | JWT           | 10/m         | Legacy upload |
| `/metrics`              | GET    | Internal      | 10/s         | Prometheus |

## 9. Action Items

1. [x] Fix backend Dockerfile (multi-stage, no dev deps, healthcheck)
2. [x] Fix frontend next.config.ts (add standalone output)
3. [x] Create production docker-compose.yml
4. [x] Create Nginx reverse proxy configuration
5. [x] Create environment variable templates
6. [x] Create backup and recovery scripts
7. [ ] Generate TLS certificates (Let's Encrypt or internal CA)
8. [ ] Set up CI/CD pipeline
9. [ ] Configure Sentry for error tracking
10. [ ] Set up monitoring alerts (Prometheus + Alertmanager)

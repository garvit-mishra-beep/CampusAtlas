# Deployment Guide

This document covers deployment topologies, orchestration options, and local infrastructure setup guides for **CampusAtlas**.

---

## 1. Local Stack Architecture (Docker Compose)

For development, testing, and initial staging, the entire CampusAtlas stack can be run locally using `docker-compose.yml`.

```
                  ┌──────────────────────┐
                  │  docker-compose.yml   │
                  └──────────┬───────────┘
                             │
      ┌──────────────┬───────┴──────┬──────────────┐
      ▼              ▼              ▼              ▼
┌───────────┐  ┌───────────┐  ┌───────────┐  ┌───────────┐
│  FastAPI  │  │ Next.js   │  │Postgres 16│  │  Redis 7  │
│  (app)    │  │ (web)     │  │+ pgvector │  │ (+ queue) │
└───────────┘  └───────────┘  └───────────┘  └───────────┘
```

* **Backend API**: Exposed at `http://localhost:8000`.
* **Frontend Web**: Exposed at `http://localhost:3000`.
* **MinIO Object Storage**: Exposed at `http://localhost:9000` (Console UI at `http://localhost:9001`).
* **PostgreSQL Database**: Port `5432` with automatic database schema setup via `init.sql` (`docker/init.sql`).
* **Redis DB**: Port `6379`.

---

## 2. Production Deployment (V1 Target)

CampusAtlas targets a single-institution scaling model to avoid premature infrastructure complexity.

```mermaid
graph TD
    User([User Request]) --> Gateway[Nginx / ALB SSL Termination]
    Gateway -->|/api/*| FastAPI[FastAPI App Instance]
    Gateway -->|/*| NextJS[Next.js SSR Instance]
    FastAPI --> DB[(RDS PostgreSQL 16 + pgvector)]
    FastAPI --> Redis[(ElastiCache Redis)]
    FastAPI --> S3[(AWS S3 / MinIO)]
    Worker[ARQ Background Worker] --> S3
    Worker --> DB
    Worker --> Redis
```

### Infrastructure Specs
- **Virtual Server**: A single medium-sized VM (e.g., AWS EC2 `t3.large`, GCP `e2-standard-2`) or a lightweight PaaS (Fly.io, Railway) running Docker containers is sufficient for v1.
- **Durable Store**: AWS RDS PostgreSQL 16 or any hosted PostgreSQL supporting `pgvector 0.7.0+`.
- **Blob Storage**: AWS S3 or an on-premise S3-compatible service (MinIO) for storing raw circular PDFs and assets.
- **Task Queue**: Managed Redis instance (ElastiCache, Redis Labs) for queueing ARQ parsing tasks.

# CampusAtlas V1 — Production Docker Guide

## Overview

The production stack is defined in `infrastructure/docker-compose.prod.yml`. It includes **9 services** across **2 isolated networks**, with persistent volumes, health checks, and automatic restart policies.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Frontend Network                         │
│                                                              │
│  Internet ──► Nginx (:80/:443) ──► Frontend (:3000)         │
│                       │                                      │
│                       └──────────► Backend (:8000)           │
└─────────────────────────────────┬────────────────────────────┘
                                  │
┌─────────────────────────────────▼────────────────────────────┐
│                      Backend Network (internal)               │
│                                                              │
│  Backend ──┬──► PostgreSQL (:5432)                           │
│            ├──► Redis (:6379)                                │
│            ├──► Qdrant (:6333)                               │
│            └──► Temporal (:7233)                             │
│                                                              │
│  Worker ───┬──► PostgreSQL                                   │
│            ├──► Qdrant                                       │
│            └──► Temporal                                     │
└──────────────────────────────────────────────────────────────┘
```

## Prerequisites

- Docker Engine 24+ and Docker Compose v2+
- 12 vCPU, 22 GB RAM, 140 GB storage (minimum)
- DNS record pointing to the host (for TLS)
- Ollama or compatible LLM provider (if using local generation)

## Quick Start

### 1. Set up environment variables

```bash
cd infrastructure

# Create Docker Compose environment
cp env/compose.env.template .env
# Edit .env with strong passwords

# Create backend environment
cp env/backend.env.template env/backend.env
# Edit env/backend.env with correct values
```

### 2. Generate TLS certificates (if you have a domain)

```bash
# Using Let's Encrypt with certbot:
docker run --rm -p 80:80 -v ./nginx/ssl:/etc/letsencrypt \
  certbot/certbot certonly --standalone -d your-domain.com

# Copy certificates to nginx/ssl/
cp -r /etc/letsencrypt/live/your-domain.com/* ./nginx/ssl/
```

For development/testing without a domain, generate a self-signed certificate:

```bash
mkdir -p nginx/ssl
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout nginx/ssl/key.pem \
  -out nginx/ssl/cert.pem \
  -subj "/CN=campusatlas.local"
```

### 3. Build and deploy

```bash
# Build all images
docker compose -f docker-compose.prod.yml build

# Start the stack (daemon mode)
docker compose -f docker-compose.prod.yml --env-file .env up -d

# Follow logs
docker compose -f docker-compose.prod.yml logs -f

# Check service status
docker compose -f docker-compose.prod.yml ps
```

### 4. Verify deployment

```bash
# Check all health endpoints
curl -f http://localhost/health           # Should return {"status":"ok"}
curl -f http://localhost/health/ready     # Should return 200

# Check individual services
docker compose -f docker-compose.prod.yml ps --all

# View logs for a specific service
docker compose -f docker-compose.prod.yml logs backend
```

## Service Details

### Reverse Proxy (Nginx)
- **Image:** nginx:1.27-alpine
- **Ports:** 80 (HTTP), 443 (HTTPS)
- **Features:** TLS termination, rate limiting, compression, caching, security headers
- **Configuration:** `infrastructure/nginx/nginx.conf`

### Frontend (Next.js)
- **Build:** `frontend/Dockerfile` (3-stage: deps → builder → runner)
- **Internal Port:** 3000
- **Environment:** `NODE_ENV=production`, `NEXT_PUBLIC_API_URL`
- **Health:** HTTP GET to localhost:3000

### Backend API (FastAPI)
- **Build:** `backend/Dockerfile` (2-stage: builder → production)
- **Internal Port:** 8000
- **Workers:** 4 (Uvicorn)
- **Health:** HTTP GET to localhost:8000/health
- **Dependencies:** PostgreSQL, Redis, Qdrant, Temporal (all must be healthy before startup)
- **Start Period:** 60s (allows time for embedding model to load)

### Ingestion Worker
- **Build:** `backend/Dockerfile.worker`
- **Command:** `python worker.py`
- **Dependencies:** PostgreSQL, Qdrant, Temporal

### PostgreSQL
- **Image:** postgres:16-alpine
- **Volume:** `postgres-data` at `/var/lib/postgresql/data`
- **Credentials:** From `.env` file (never hardcoded)

### Redis
- **Image:** redis:7-alpine
- **Volume:** `redis-data` at `/data`
- **Persistence:** AOF enabled (`--appendonly yes`)
- **Password:** From `REDIS_PASSWORD` env var

### Qdrant
- **Image:** qdrant/qdrant:v1.10.0
- **Volumes:** `qdrant-data` at `/qdrant/storage`, `qdrant-snapshots` at `/qdrant/snapshots`

### Temporal
- **Image:** temporalio/auto-setup:1.23.0
- **Backend:** PostgreSQL (stores workflow state)
- **Start Period:** 45s (auto-setup creates tables)

### Temporal Admin UI
- **Image:** temporalio/ui:2.20.0
- **Internal Port:** 8080
- **Purpose:** Workflow debugging and monitoring

## Service Dependencies & Startup Order

```
Step 1: PostgreSQL, Redis     (start immediately)
Step 2: Qdrant                (after PostgreSQL)
Step 3: Temporal              (after PostgreSQL — auto-creates tables)
Step 4: Backend API           (after PostgreSQL, Redis, Qdrant, Temporal)
Step 5: Worker                (after Temporal, PostgreSQL, Qdrant)
Step 6: Frontend              (after Backend)
Step 7: Nginx                 (after Frontend and Backend)
```

Docker Compose `depends_on` with `condition: service_healthy` enforces this order.

## Resource Limits

To prevent resource starvation, add these resource limits to `docker-compose.prod.yml`:

```yaml
services:
  backend:
    deploy:
      resources:
        limits:
          cpus: "2"
          memory: "4G"
        reservations:
          cpus: "1"
          memory: "2G"
```

(Apply similarly to other services based on the Resource Estimates table in DEPLOYMENT_AUDIT.md)

## Production Checklist

- [ ] All `.env` files created with strong, unique passwords
- [ ] TLS certificates installed in `infrastructure/nginx/ssl/`
- [ ] Domain DNS points to the host
- [ ] Firewall allows ports 80 and 443 (only)
- [ ] Internal ports (5432, 6379, 6333, 7233) are NOT exposed to the internet
- [ ] `JWT_SECRET` is a random 64-character hex string
- [ ] `ADMIN_PASSWORD_HASH` is set (generate with `python backend/tools/create_admin.py`)
- [ ] `GENERATION_API_BASE` points to a reachable LLM provider
- [ ] `CORS_ORIGINS` is set to the actual frontend URL
- [ ] Logging is configured with log rotation
- [ ] Backup schedule is configured (see BACKUP_AND_RECOVERY.md)
- [ ] Monitoring alerts are configured (see OPERATIONS_RUNBOOK.md)

## Troubleshooting

### Service won't start

```bash
# Check logs
docker compose -f docker-compose.prod.yml logs <service-name>

# Check health
docker inspect --format='{{json .State.Health}}' campusatlas-<service>

# Force recreate
docker compose -f docker-compose.prod.yml up -d --force-recreate <service-name>
```

### Connection refused between services

Services communicate over Docker's internal DNS (service name = hostname). Ensure:
1. Services are on the same Docker network
2. Service names in `.env` match service names in compose file
3. No firewalls blocking internal Docker networking

### Database connection errors

```bash
# Test PostgreSQL connectivity
docker exec campusatlas-postgres pg_isready -U campusatlas

# Check PostgreSQL logs
docker compose -f docker-compose.prod.yml logs postgres

# Reset database (destroys all data)
docker compose -f docker-compose.prod.yml down -v
docker compose -f docker-compose.prod.yml up -d postgres
```

### Volume permission issues

```bash
# Fix permissions on host-mounted volumes
docker run --rm -v postgres-data:/data alpine chown -R 999:999 /data
docker run --rm -v qdrant-data:/data alpine chown -R 1000:1000 /data
```

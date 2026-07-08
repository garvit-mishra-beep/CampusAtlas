# CampusAtlas V1 — Operations Runbook

## Overview

This runbook covers day-2 operations for CampusAtlas V1 production deployments. It is organized by operational scenario. Each entry includes symptoms, diagnosis steps, and resolution actions.

## Table of Contents

1. [Service Management](#1-service-management)
2. [Health Verification](#2-health-verification)
3. [Logging and Monitoring](#3-logging-and-monitoring)
4. [Common Issues](#4-common-issues)
5. [Alert Handling](#5-alert-handling)
6. [Incident Response](#6-incident-response)
7. [Known Failure Modes](#7-known-failure-modes)
8. [Maintenance Procedures](#8-maintenance-procedures)

---

## 1. Service Management

### View Service Status

```bash
docker compose -f infrastructure/docker-compose.prod.yml ps
docker compose -f infrastructure/docker-compose.prod.yml ps --all
```

### View Logs

```bash
# All services (tail)
docker compose -f infrastructure/docker-compose.prod.yml logs -f

# Specific service
docker compose -f infrastructure/docker-compose.prod.yml logs -f backend
docker compose -f infrastructure/docker-compose.prod.yml logs -f worker

# Last N lines
docker compose -f infrastructure/docker-compose.prod.yml logs --tail=100 backend

# Since a timestamp
docker compose -f infrastructure/docker-compose.prod.yml logs --since=2026-07-07T10:00:00 backend
```

### Restart a Service

```bash
docker compose -f infrastructure/docker-compose.prod.yml restart backend
docker compose -f infrastructure/docker-compose.prod.yml restart nginx
```

### Scale a Service

```bash
# Backend can scale horizontally (stateless)
docker compose -f infrastructure/docker-compose.prod.yml up -d --scale backend=3

# Worker should scale with caution (Temporal handles task distribution)
docker compose -f infrastructure/docker-compose.prod.yml up -d --scale worker=2
```

### Stop / Start the Stack

```bash
# Graceful stop
docker compose -f infrastructure/docker-compose.prod.yml down

# Stop and remove volumes (DESTROYS DATA)
docker compose -f infrastructure/docker-compose.prod.yml down -v

# Start
docker compose -f infrastructure/docker-compose.prod.yml up -d

# Full rebuild
docker compose -f infrastructure/docker-compose.prod.yml build --no-cache
docker compose -f infrastructure/docker-compose.prod.yml up -d
```

---

## 2. Health Verification

### Quick Health Check

```bash
# Liveness
curl -f http://localhost/health && echo "OK" || echo "FAIL"

# Readiness (all dependencies)
curl -f http://localhost/health/ready && echo "OK" || echo "FAIL"
```

### Detailed Health (Admin API)

```bash
# Requires admin JWT token
curl -s http://localhost/api/admin/system/health \
  -H "Authorization: Bearer $ADMIN_TOKEN" | jq .
```

### Docker Health Status

```bash
# Check all health statuses
for service in nginx frontend backend postgres redis qdrant temporal; do
  status=$(docker inspect --format='{{json .State.Health.Status}}' "campusatlas-${service}" 2>/dev/null)
  echo "${service}: ${status:-unknown}"
done
```

### Prometheus Metrics

```bash
# Raw metrics
curl -s http://localhost/api/metrics | grep -E "^(http_|infrastructure_)"

# Application metrics (via /metrics endpoint)
curl -s http://localhost:8000/metrics
```

---

## 3. Logging and Monitoring

### Log Locations

All logs go to Docker's logging driver (json-file by default):

| Service | Log Location | Format |
|---------|-------------|--------|
| Backend | `docker logs campusatlas-backend` | Structured JSON |
| Frontend | `docker logs campusatlas-frontend` | Next.js stdout |
| Nginx | `docker logs campusatlas-nginx` | Combined format |
| PostgreSQL | `docker logs campusatlas-postgres` | PostgreSQL format |
| Worker | `docker logs campusatlas-worker` | Structured JSON |

Log rotation is configured with:
- Max size: 10 MB per file
- Max files: 3
- Configured in `docker-compose.prod.yml` under `x-logging`

### Metrics Endpoints

| Endpoint | Description | Access |
|----------|-------------|--------|
| `/health` | Liveness probe | Public |
| `/health/live` | Liveness probe (alias) | Public |
| `/health/ready` | Readiness with dependency checks | Public |
| `/metrics` | Prometheus metrics | Internal only (via Nginx) |
| `/admin/system/metrics` | Admin dashboard metrics | Admin JWT |
| `/admin/system/health` | Detailed system health | Admin JWT |
| `/admin/system/alerts` | Active system alerts | Admin JWT |

### Key Prometheus Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `http_requests_total` | Counter | Total HTTP requests by method, path, status |
| `http_requests_in_flight` | Gauge | Concurrent requests |
| `http_request_duration_seconds` | Histogram | Request latency |
| `retrieval_latency_seconds` | Histogram | Retrieval pipeline latency |
| `generation_latency_seconds` | Histogram | LLM generation latency |
| `questions_answered_total` | Counter | Questions answered by intent |
| `fallback_responses_total` | Counter | Fallback responses (no answer found) |
| `documents_uploaded_total` | Counter | Documents uploaded |
| `documents_indexed_total` | Counter | Documents indexed |
| `infrastructure_status` | Gauge | Dependency health (1=up, 0=down) |

---

## 4. Common Issues

### 4.1 PostgreSQL Connection Refused

**Symptoms:** Backend logs show `connection refused` or `could not connect to server`
**Diagnosis:**
```bash
docker compose -f infrastructure/docker-compose.prod.yml logs postgres | tail -50
docker exec campusatlas-postgres pg_isready -U campusatlas
```
**Resolution:**
```bash
docker compose -f infrastructure/docker-compose.prod.yml restart postgres
# If the data directory is corrupted, restore from backup
```

### 4.2 Qdrant Not Reachable

**Symptoms:** Backend logs show `Connection refused` to Qdrant
**Diagnosis:**
```bash
docker compose -f infrastructure/docker-compose.prod.yml logs qdrant | tail -20
curl -sf http://localhost:6333/health
```
**Resolution:**
```bash
docker compose -f infrastructure/docker-compose.prod.yml restart qdrant
```

### 4.3 Temporal Workflow Not Starting

**Symptoms:** Document upload returns `Failed to start ingestion workflow`
**Diagnosis:**
```bash
docker compose -f infrastructure/docker-compose.prod.yml logs temporal | tail -30
docker compose -f infrastructure/docker-compose.prod.yml logs worker | tail -30
```
**Resolution:**
```bash
# Restart Temporal first, then the worker
docker compose -f infrastructure/docker-compose.prod.yml restart temporal
sleep 30
docker compose -f infrastructure/docker-compose.prod.yml restart worker
```

### 4.4 LLM Generation Failing

**Symptoms:** Query returns "Error generating answer" or empty responses
**Diagnosis:**
```bash
docker compose -f infrastructure/docker-compose.prod.yml logs backend | grep -i "generation"
# Check if the model is available
curl -sf http://ollama:11434/api/tags
```
**Resolution:**
```bash
# Pull the model if missing
docker exec campusatlas-ollama ollama pull gemma3:4b
# Restart backend to reconnect
docker compose -f infrastructure/docker-compose.prod.yml restart backend
```

### 4.5 Disk Space Full

**Symptoms:** Docker errors about no space left, Qdrant write failures
**Diagnosis:**
```bash
docker system df
df -h /var/lib/docker
```
**Resolution:**
```bash
# Clean unused Docker resources
docker system prune -af --volumes

# Clean old backups
# Remove backups older than 30 days
Get-ChildItem ./backups -Directory | Where-Object { $_.CreationTime -lt (Get-Date).AddDays(-30) } | Remove-Item -Recurse
```

### 4.6 Rate Limiting Blocking Legitimate Traffic

**Symptoms:** Users getting 429 errors during normal use
**Diagnosis:**
```bash
docker compose -f infrastructure/docker-compose.prod.yml logs nginx | grep "429"
```
**Resolution:**
```bash
# Adjust rate limits in nginx.conf and reload
docker exec campusatlas-nginx nginx -s reload
```

---

## 5. Alert Handling

### Alert: Backend Health Check Failing

**Severity:** Critical
**Response:** Immediate
**Steps:**
1. Check if the backend container is running: `docker ps | grep campusatlas-backend`
2. Check logs: `docker compose logs --tail=50 backend`
3. Check dependencies (PostgreSQL, Redis, Qdrant, Temporal)
4. Restart backend: `docker compose restart backend`

### Alert: High Request Latency (p99 > 5s)

**Severity:** Warning
**Response:** Within 1 hour
**Steps:**
1. Check backend resource usage: `docker stats campusatlas-backend`
2. Check database query performance
3. Check if LLM provider is slow
4. Consider scaling backend: `docker compose up -d --scale backend=3`

### Alert: Document Upload Failing

**Severity:** High
**Response:** Within 2 hours
**Steps:**
1. Check worker logs: `docker compose logs --tail=50 worker`
2. Check Temporal health: `docker compose logs temporal`
3. Verify document storage space
4. Check file type and size compliance

### Alert: Authentication Errors (>10% failure rate)

**Severity:** High
**Response:** Immediate (possible attack)
**Steps:**
1. Check login rate in Nginx logs
2. Check for brute-force patterns
3. Verify JWT_SECRET hasn't changed
4. Check if database is reachable (user lookup)

### Alert: Disk Usage > 85%

**Severity:** Warning
**Response:** Within 24 hours
**Steps:**
1. Run `docker system df` to identify space usage
2. Clean Docker build cache: `docker builder prune -af`
3. Remove old backups
4. Consider increasing storage allocation

---

## 6. Incident Response

### Severity Levels

| Level | Definition | Response Time | Escalation |
|-------|-----------|---------------|------------|
| **SEV-1** | Complete service outage | 15 minutes | Engineering Lead + CTO |
| **SEV-2** | Major feature impairment | 1 hour | Engineering Lead |
| **SEV-3** | Minor feature impairment | 4 hours | On-call engineer |
| **SEV-4** | Cosmetic / non-functional | Next business day | Engineering team |

### Incident Response Flow

1. **Detect** — Automated alert or user report
2. **Triage** — Determine severity and affected components
3. **Diagnose** — Gather logs, metrics, and status
4. **Mitigate** — Apply immediate fix or workaround
5. **Resolve** — Apply permanent fix
6. **Review** — Post-incident analysis and prevention

### Incident Template

```markdown
## Incident Report

**Date:** YYYY-MM-DD
**Severity:** SEV-1/2/3/4
**Duration:** HH:MM
**Affected:** [Services affected]

### Summary
[Brief description]

### Timeline
- HH:MM — Alert triggered
- HH:MM — Engineer acknowledged
- HH:MM — Root cause identified
- HH:MM — Mitigation applied
- HH:MM — Service restored

### Root Cause
[Technical explanation]

### Resolution
[Steps taken to fix]

### Prevention
[Changes to prevent recurrence]
```

---

## 7. Known Failure Modes

| Failure Mode | Probability | Impact | Detection | Mitigation |
|-------------|------------|--------|-----------|------------|
| PostgreSQL goes down | Low | High | Health check | Automatic restart, restore from backup |
| Qdrant corrupted | Low | High | Health check, query errors | Restore from snapshot, re-index |
| Temporal loses workflow state | Low | Medium | Workflow failures | Temporal auto-setup, backup |
| LLM provider unavailable | Medium | High (queries fail) | Health check, generation errors | Fallback response, provider failover |
| Disk space exhaustion | Medium | High | Monitoring alert | Automated cleanup, alerts |
| Rate limit DDoS | Low | Medium | Nginx 429 logs | Cloud WAF, rate limiting tuned |
| JWT secret leaked | Low | Critical | Security audit | Rotate secret, force re-login |
| Memory exhaustion (embedding model) | Medium | High | OOM kills, health check fails | Resource limits in Docker |
| Network partition between containers | Low | Medium | Connection refused errors | Docker network restart |

---

## 8. Maintenance Procedures

### Database Migration

```bash
# Run migrations manually
docker exec campusatlas-backend alembic upgrade head

# Check migration status
docker exec campusatlas-backend alembic current
```

### Certificate Renewal

```bash
# Automatic renewal (Let's Encrypt)
docker run --rm -p 80:80 -v ./nginx/ssl:/etc/letsencrypt certbot/certbot renew

# Reload Nginx to pick up new certs
docker exec campusatlas-nginx nginx -s reload
```

### Backup Verification (Weekly)

```bash
# Verify the latest backup
.\infrastructure\scripts\verify_backup.ps1
```

### Security Patch Application

```bash
# 1. Pull latest base images
docker compose -f infrastructure/docker-compose.prod.yml pull

# 2. Rebuild all services
docker compose -f infrastructure/docker-compose.prod.yml build --pull

# 3. Recreate containers with new images
docker compose -f infrastructure/docker-compose.prod.yml up -d

# 4. Verify health
curl -f http://localhost/health/ready
```

### Emergency Stop (All Services)

```bash
# Graceful
docker compose -f infrastructure/docker-compose.prod.yml down

# Force stop (if graceful fails)
docker compose -f infrastructure/docker-compose.prod.yml kill

# Hard stop (Docker daemon level)
docker container stop $(docker container ls -q --filter "name=campusatlas-")
```

### Emergency Restart (All Services)

```bash
docker compose -f infrastructure/docker-compose.prod.yml down
sleep 5
docker compose -f infrastructure/docker-compose.prod.yml up -d
```

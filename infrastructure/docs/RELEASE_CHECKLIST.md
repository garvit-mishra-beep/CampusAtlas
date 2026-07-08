# CampusAtlas V1.0.0 — Release Checklist

## Version Information

- **Version:** 1.0.0
- **Release Date:** 2026-07-07
- **Release Type:** Initial Production Release

---

## Pre-Release Checks

### 1. Code Quality
- [ ] All tests pass (`pytest`)
- [ ] All lint checks pass (`ruff`, `black`, `eslint`)
- [ ] Type checking passes (`mypy`, `tsc`)
- [ ] No known critical or high-severity bugs
- [ ] All TODO/FIXME/HACK comments reviewed
- [ ] Security audit completed (see SECURITY_AUDIT_REPORT.md)

### 2. Build Verification
- [ ] Backend Docker image builds successfully
- [ ] Frontend Docker image builds successfully
- [ ] Worker Docker image builds successfully
- [ ] Nginx Docker image builds successfully
- [ ] Production Docker Compose parses without errors

### 3. Environment Configuration
- [ ] All required environment variables documented
- [ ] `.env.template` files are up to date
- [ ] Production `.env` files created (not committed)
- [ ] Secrets generated (JWT_SECRET, passwords)
- [ ] TLS certificates obtained and installed
- [ ] `CORS_ORIGINS` set to production domain

### 4. Infrastructure
- [ ] Docker volumes configured for all stateful services
- [ ] Named networks configured with isolation
- [ ] HEALTHCHECK on every service
- [ ] Resource limits defined
- [ ] Restart policies configured
- [ ] Log rotation configured

### 5. Security
- [ ] Security headers tested (see REVERSE_PROXY_CONFIGURATION.md)
- [ ] Rate limiting tested
- [ ] JWT signing key is strong (min 32 chars)
- [ ] Admin password hash is set
- [ ] Postgres credentials use strong passwords
- [ ] No secrets in Git history
- [ ] HTTPS-only (HTTP → HTTPS redirect)

### 6. Backup & Recovery
- [ ] Backup scripts tested
- [ ] Restore procedures verified
- [ ] RTO/RPO documented
- [ ] Off-site backup location configured

---

## Deployment Steps

### Phase 1: Environment Setup

```bash
# 1. Pull repository
git checkout main
git pull origin main

# 2. Create environment files
cp infrastructure/env/backend.env.template infrastructure/env/backend.env
cp infrastructure/env/compose.env.template infrastructure/.env

# 3. Generate secrets and fill in all values
#    openssl rand -hex 32 for JWT_SECRET
#    openssl rand -base64 24 for passwords

# 4. Obtain TLS certificates
#    See REVERSE_PROXY_CONFIGURATION.md
```

### Phase 2: Build and Deploy

```bash
# 5. Build all images
docker compose -f infrastructure/docker-compose.prod.yml build --pull

# 6. Start the stack
docker compose -f infrastructure/docker-compose.prod.yml --env-file infrastructure/.env up -d

# 7. Verify all services are healthy
watch docker compose -f infrastructure/docker-compose.prod.yml ps
```

### Phase 3: Verification

```bash
# 8. Health checks
curl -f http://localhost/health
curl -f http://localhost/health/ready
curl -f https://your-domain.com/health

# 9. Log in and test
#    Open https://your-domain.com in browser
#    Log in with admin credentials
#    Upload a document
#    Ask a question
```

---

## Rollback Checklist

### Pre-Rollback
- [ ] Identify the reason for rollback
- [ ] Notify stakeholders
- [ ] Ensure previous Docker image tags are available

### Rollback Steps

```bash
# 1. Revert to previous Docker images
docker compose -f infrastructure/docker-compose.prod.yml down

# 2. Restore previous images (if using specific tags)
docker pull campusatlas-backend:previous-tag
docker pull campusatlas-frontend:previous-tag

# 3. Update compose file to use previous tags

# 4. Restore database (if schema changed)
#    See BACKUP_AND_RECOVERY.md

# 5. Restart
docker compose -f infrastructure/docker-compose.prod.yml up -d

# 6. Verify
curl -f http://localhost/health/ready
```

### Post-Rollback
- [ ] Verify all services healthy
- [ ] Verify user authentication works
- [ ] Verify document operations work
- [ ] Pin the root cause
- [ ] Schedule fix for next release

---

## Post-Release Tasks

- [ ] Tag the release in Git: `git tag v1.0.0 && git push --tags`
- [ ] Create GitHub release with release notes
- [ ] Update deployment documentation
- [ ] Notify users/stakeholders
- [ ] Schedule post-release review
- [ ] Update support matrix

---

## Deployment Verification Matrix

| Component | Status | Notes |
|-----------|--------|-------|
| Nginx (80/443) | ☐ | |
| Frontend (Next.js) | ☐ | |
| Backend API (FastAPI) | ☐ | |
| Ingestion Worker | ☐ | |
| PostgreSQL | ☐ | |
| Redis | ☐ | |
| Qdrant | ☐ | |
| Temporal | ☐ | |
| Temporal UI | ☐ | |
| Health Checks | ☐ | All pass |
| HTTPS | ☐ | Valid cert, redirect works |
| Authentication | ☐ | Login, register, JWT |
| Admin Portal | ☐ | Upload, list, delete |
| Query | ☐ | Non-streaming |
| Streaming | ☐ | SSE works |
| Ingestion | ☐ | Upload → process → index |
| Metrics | ☐ | Prometheus endpoint |
| Logging | ☐ | Structured logs |
| Backup | ☐ | Script runs successfully |
| Rate Limiting | ☐ | 429 on excessive requests |

---

## Sign-Off

| Role | Name | Date | Signature |
|------|------|------|-----------|
| Engineering Lead | | | |
| QA Lead | | | |
| Security Lead | | | |
| Product Owner | | | |
| DevOps Lead | | | |

# CampusAtlas V1.0.0 — Release Bundle Guide

## Overview

The release bundle contains everything needed to deploy and operate CampusAtlas V1.0.0. It is generated automatically by the `release.yml` workflow and attached to each GitHub Release.

## Bundle Contents

```
release-v1.0.0/
│
├── Documentation/
│   ├── RELEASE_NOTES_v1.0.0.md       # Release notes
│   ├── RELEASE_CHECKLIST.md          # Deployment checklist
│   ├── PRODUCTION_DOCKER_GUIDE.md    # Docker deployment guide
│   ├── ENVIRONMENT_CONFIGURATION.md  # Environment variables reference
│   ├── REVERSE_PROXY_CONFIGURATION.md # Nginx/TLS setup
│   ├── BACKUP_AND_RECOVERY.md        # Backup procedures
│   └── OPERATIONS_RUNBOOK.md         # Day-2 operations
│
├── Configuration/
│   ├── docker-compose.prod.yml       # Production Docker Compose
│   ├── backend.env.template          # Backend environment template
│   ├── compose.env.template          # Compose environment template
│   └── nginx.conf                    # Nginx reverse proxy config
│
├── Metadata/
│   ├── version.json                  # Version metadata (machine-readable)
│   └── checksums.txt                 # SHA256 checksums of critical files
```

## File Descriptions

### Documentation

| File | Purpose | Audience |
|------|---------|----------|
| `RELEASE_NOTES_v1.0.0.md` | What's new in this release | All stakeholders |
| `RELEASE_CHECKLIST.md` | Step-by-step deployment & rollback | DevOps |
| `PRODUCTION_DOCKER_GUIDE.md` | How to deploy the Docker stack | DevOps |
| `ENVIRONMENT_CONFIGURATION.md` | All environment variables documented | Developers, DevOps |
| `REVERSE_PROXY_CONFIGURATION.md` | Nginx config, TLS, rate limiting | DevOps |
| `BACKUP_AND_RECOVERY.md` | Backup scripts, RTO/RPO | DevOps |
| `OPERATIONS_RUNBOOK.md` | Incident response, maintenance | On-call engineers |

### Configuration Files

| File | Purpose |
|------|---------|
| `docker-compose.prod.yml` | Production Docker Compose (9 services, 2 networks) |
| `backend.env.template` | Template for `env/backend.env` |
| `compose.env.template` | Template for infrastructure `.env` |
| `nginx.conf` | Production Nginx config (TLS, rate limiting, caching) |

### Metadata

| File | Format | Content |
|------|--------|---------|
| `version.json` | JSON | Version, commit SHA, build date, image tags |
| `checksums.txt` | Text | SHA256 checksums in `sha256sum` format |

## Version Metadata Schema

```json
{
  "version": "1.0.0",
  "tag": "v1.0.0",
  "commit": "a1b2c3d4e5f6...",
  "commit_short": "a1b2c3d",
  "build_date": "2026-07-07T12:00:00Z",
  "repository": "https://github.com/anomalyco/campusatlas",
  "go_package": "ghcr.io/anomalyco/campusatlas-backend",
  "images": {
    "backend": "ghcr.io/anomalyco/campusatlas-backend:1.0.0",
    "worker": "ghcr.io/anomalyco/campusatlas-worker:1.0.0",
    "frontend": "ghcr.io/anomalyco/campusatlas-frontend:1.0.0",
    "nginx": "ghcr.io/anomalyco/campusatlas-nginx:1.0.0"
  }
}
```

## Installation

```bash
# Download release bundle from GitHub Release page
wget https://github.com/anomalyco/campusatlas/releases/download/v1.0.0/release-bundle-1.0.0.zip

# Extract
unzip release-bundle-1.0.0.zip -d campusatlas-v1.0.0

# Verify checksums
cd campusatlas-v1.0.0
sha256sum -c checksums.txt

# Follow the deployment guide
# See: PRODUCTION_DOCKER_GUIDE.md
```

## Container Images

Docker images are published to GitHub Container Registry (GHCR):

| Image | Pull Command |
|-------|-------------|
| Backend | `docker pull ghcr.io/anomalyco/campusatlas-backend:1.0.0` |
| Worker | `docker pull ghcr.io/anomalyco/campusatlas-worker:1.0.0` |
| Frontend | `docker pull ghcr.io/anomalyco/campusatlas-frontend:1.0.0` |
| Nginx | `docker pull ghcr.io/anomalyco/campusatlas-nginx:1.0.0` |

Image tags follow semantic versioning:
- `:1.0.0` — exact version
- `:latest` — latest stable release
- `:a1b2c3d` — specific commit SHA

## Version Compatibility

| Component | Required Version | Compatible Versions |
|-----------|-----------------|---------------------|
| Docker Engine | 24+ | 24.x, 25.x, 26.x |
| Docker Compose | v2+ | v2.20+ |
| PostgreSQL | 16 | 16.x |
| Redis | 7 | 7.x |
| Qdrant | 1.10+ | 1.10.x, 1.11.x |
| Temporal | 1.23+ | 1.23.x, 1.24.x |
| Python | 3.12 | 3.12.x |
| Node.js | 20 | 20.x |

## Verification

After downloading the bundle, verify:

```bash
# 1. Check version
cat version.json | python3 -m json.tool

# 2. Verify checksums
sha256sum -c checksums.txt

# 3. Validate docker-compose
docker compose -f docker-compose.prod.yml config

# 4. Validate nginx config
docker run --rm -v $PWD/nginx.conf:/etc/nginx/nginx.conf:ro nginx:1.27-alpine nginx -t
```

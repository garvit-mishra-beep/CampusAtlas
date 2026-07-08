# Changelog

All notable changes to CampusAtlas V1 are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.0.0] — 2026-07-07

### Added

#### Core System
- Grounded question answering with hybrid retrieval (semantic + BM25)
- Tiered access control (3 tiers) enforced server-side from JWT
- Multi-format document ingestion (PDF, DOCX, TXT)
- Prompt injection defense (system prompt + input sanitizer + similarity verification)
- RAG evaluation framework with 6 benchmark suites

#### Administration
- Admin portal with document management dashboard
- Document upload, list, status, delete, re-index
- Role-based access (admin, student)
- Audit logging for all admin actions

#### API
- RESTful API with JWT authentication
- Server-Sent Events (SSE) streaming for real-time answers
- Prometheus metrics endpoint
- Health/liveness/readiness endpoints

#### Security
- JWT authentication (HMAC-SHA256, configurable expiry)
- Rate limiting on auth (5/min), API (100/s), upload (10/min), stream (20/s)
- Input sanitization with active injection blocking
- Request body size limits
- Security headers (HSTS, CSP, X-Frame-Options, etc.)
- MIME validation with magic-byte checking
- Non-root Docker containers
- Bcrypt password hashing

#### Observability
- Structured JSON logging with request ID tracing
- Prometheus metrics (HTTP, retrieval, generation, infrastructure)
- System health monitoring with per-dependency checks
- Alert evaluation engine

#### Operations
- Production Docker Compose (9 services, 2 networks, persistent volumes)
- Nginx reverse proxy with TLS termination
- PostgreSQL custom-format backups
- Qdrant snapshot backups
- Backup and restore scripts (PowerShell)
- Operations runbook with 20+ scenarios

#### CI/CD
- GitHub Actions CI pipeline (lint, type-check, test, build)
- AI quality gates (retrieval, grounding, citation, governance, unknown-Q)
- Security scanning (pip-audit, npm-audit, Trivy, trufflehog, license check)
- Container build pipeline (4 images, semantic tags, GHCR push)
- Release automation (version metadata, checksums, GitHub Release)
- Deployment validation workflow
- End-to-end smoke tests (login → upload → ingest → query → verify)

### Changed
- Backend Dockerfile: multi-stage build, no dev deps, healthcheck, non-root user
- Frontend Dockerfile: standalone output enabled in next.config.ts
- Legacy upload endpoint: now requires JWT authentication
- Input sanitizer: from log-only to active blocking on injection detection
- Streaming endpoint: added 120s per-chunk timeout, sanitized error messages
- .env.example: updated with stronger defaults and documentation

### Fixed
- Missing authentication on `/documents/upload` and `/documents/{id}`
- Missing rate limiting on `/auth/login`
- Missing request body size limits
- Missing security headers on HTTP responses
- Exception leak in streaming error responses
- Weak JWT_SECRET default in configuration

### Security
- [SEC-001] Authentication bypass on legacy upload endpoint → Critical
- [SEC-002] Missing rate limiting on login → High
- [SEC-003] Prompt injection detection did not block → High
- [SEC-004] Weak JWT secret accepted → High
- [SEC-005] No request body size limits → Medium
- [SEC-006] Exception details leaked in SSE → Medium
- [SEC-007] No streaming timeout → Medium
- [SEC-008] No security headers on responses → Medium

---

## [0.1.0] — 2026-06-01

### Added
- Initial project scaffold
- FastAPI backend with SQLAlchemy async
- Next.js frontend with Tailwind CSS
- PostgreSQL, Redis, Qdrant, Temporal infrastructure
- Basic document ingestion pipeline
- Initial hybrid retrieval implementation
- Basic evaluation framework setup

---

## Template

```markdown
## [X.Y.Z] — YYYY-MM-DD

### Added
- New features

### Changed
- Changes to existing functionality

### Deprecated
- Features to be removed in future releases

### Removed
- Removed features

### Fixed
- Bug fixes

### Security
- Security vulnerability fixes
```

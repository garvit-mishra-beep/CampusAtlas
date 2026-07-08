# CampusAtlas V1.0.0 Release Notes

**Release Date:** 2026-07-07

---

## Overview

CampusAtlas V1.0.0 is the initial production release of the Administrative Brain — a grounded question-answering system for university policy documents. It enables students and administrators to query institutional knowledge with citations from verified source documents.

---

## New Features

### Core System

- **Grounded Question Answering** — Ask natural language questions about university policies and receive answers with source citations
- **Hybrid Retrieval** — Combines semantic search (BERT embeddings) and keyword search (BM25) for optimal relevance
- **Tiered Access Control** — Three-tier document classification (Official, Public, Internal) enforced server-side from JWT claims
- **Multi-format Document Support** — PDF, DOCX, and TXT ingestion with automatic chunking and embedding
- **Prompt Injection Defense** — Multi-layer protection: system prompt grounding + input sanitization + similarity verification

### Administration

- **Admin Portal** — Web-based dashboard for document management, system health monitoring, and alerting
- **Document Management** — Upload, list, status tracking, delete, and re-index documents
- **Role-Based Access** — Admin and student roles with granular permission enforcement
- **Audit Logging** — All administrative actions logged with actor, action, target, and timestamp

### API & Integration

- **REST API** — Comprehensive RESTful API with JWT authentication
- **Server-Sent Events (SSE)** — Real-time streaming of generated answers
- **Prometheus Metrics** — Standard metrics endpoint for monitoring and alerting
- **Structured Logging** — JSON-formatted logs for integration with log aggregation systems

### Security

- **JWT Authentication** — HMAC-SHA256 signed tokens with configurable expiry
- **Rate Limiting** — Per-endpoint rate limiting (login: 5/min, API: 100/s, upload: 10/min)
- **Input Sanitization** — Active detection and blocking of prompt injection attempts
- **Request Size Limits** — Body size enforcement on all endpoints
- **Security Headers** — HSTS, X-Content-Type-Options, X-Frame-Options, CSP, Permissions-Policy
- **MIME Validation** — Magic-byte verification for uploaded documents (prevents disguised executables)

### Operations

- **Health Checks** — Liveness and readiness endpoints with per-dependency status
- **Automatic Recovery** — Docker HEALTHCHECK with restart policies on all services
- **Structured Logging** — Request ID tracing across the request lifecycle
- **Backup & Recovery** — Documented procedures for PostgreSQL, Qdrant, and configuration backups

---

## Technical Specifications

| Component | Technology | Version |
|-----------|-----------|---------|
| Frontend | Next.js | 15.0.0 |
| Backend | FastAPI (Python) | 3.12 |
| Database | PostgreSQL | 16 |
| Cache | Redis | 7 |
| Vector Store | Qdrant | 1.10 |
| Workflow Engine | Temporal | 1.23 |
| Embedding Model | BAAI/bge-large-en-v1.5 | — |
| LLM Provider | Ollama (gemma3:4b) | — |
| Reverse Proxy | Nginx | 1.27 |

---

## Infrastructure Requirements

| Resource | Minimum | Recommended |
|----------|---------|-------------|
| CPU | 12 vCPU | 16 vCPU |
| RAM | 22 GB | 32 GB |
| Storage | 140 GB SSD | 250 GB SSD |
| Docker Engine | 24+ | 24+ |
| Docker Compose | v2+ | v2+ |

---

## Quick Start

```bash
# Clone the repository
git clone https://github.com/anomalyco/campusatlas.git
cd campusatlas

# Deploy production stack
docker compose -f infrastructure/docker-compose.prod.yml up -d

# Verify deployment
curl http://localhost/health
```

See `infrastructure/docs/PRODUCTION_DOCKER_GUIDE.md` for detailed setup instructions.

---

## Upgrade Notes

This is the initial production release. No upgrade path from previous versions exists.

### Schema Changes

- Initial database schema with Alembic migrations
- Qdrant collections auto-created on first query

### Breaking Changes

N/A — initial release.

---

## Known Issues

1. **Single PostgreSQL instance** — No read replica or failover configured. A database outage causes complete service unavailability.
2. **Single Qdrant node** — No clustering. A Qdrant outage causes search and retrieval failures until the service recovers.
3. **Single Temporal instance** — No high-availability mode. Workflow state is lost if Temporal data is corrupted.
4. **Ollama dependency** — The LLM provider (Ollama) is required for generation. If Ollama is unreachable, the query endpoint serves fallback responses.
5. **Low default worker count** — Backend runs 4 Uvicorn workers. Under heavy load, additional workers may be needed.
6. **No CI/CD pipeline** — Deployments are currently manual via Docker Compose.

---

## Security Considerations

- **JWT_SECRET** must be a strong random value (min 32 characters). Rotate periodically.
- **ADMIN_PASSWORD_HASH** should be set before the first deployment to enable bootstrap admin.
- **TLS is required** for all production deployments. HTTP redirects to HTTPS automatically.
- **Rate limiting is configured** for all API endpoints. Adjust limits based on traffic patterns.
- **Backups should be automated** and stored off-site.

---

## Support

- **Documentation:** See `infrastructure/docs/` for deployment and operations guides
- **Issue Tracker:** https://github.com/anomalyco/campusatlas/issues
- **Security Reports:** https://github.com/anomalyco/campusatlas/security

---

## Acknowledgements

- Built with FastAPI, Next.js, Temporal, Qdrant, and Sentence-Transformers
- LLM inference powered by Ollama
- Embedding model: BAAI/bge-large-en-v1.5
- UI components with Tailwind CSS

---

## License

Proprietary — All rights reserved.

© 2026 AnomalyCo

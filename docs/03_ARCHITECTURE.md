# CampusAtlas — 03. Architecture

**Companion docs:** `02_TRD.md` (requirements), `04_DATABASE.md` (schema/governance), `05_RAG_PIPELINE.md` (retrieval mechanics), `adr/` (decision rationale)

This document covers system structure, flows, and operational concerns. Requirements live in `02_TRD.md`; if this document and the TRD ever disagree, the TRD is authoritative — treat the disagreement as a bug to fix, not a choice to pick from.

---

# 1. System Architecture

```
┌─────────────┐     ┌──────────────┐     ┌───────────────┐
│   Next.js    │────▶│   FastAPI     │────▶│  PostgreSQL 16 │
│  (frontend)  │◀────│   (API layer) │◀────│   + pgvector   │
└─────────────┘     └──────┬───────┘     └───────────────┘
                            │
                     ┌──────▼───────┐
                     │  ARQ Worker   │
                     │ (ingestion &  │
                     │  embedding)   │
                     └──────┬───────┘
                            │
                     ┌──────▼───────┐
                     │    Redis      │
                     │ (job queue +  │
                     │   caching)    │
                     └──────────────┘
```

Two independent pipelines share the same database: an async **ingestion pipeline** (upload → live) and a synchronous **query pipeline** (question → cited answer). Full mechanics of both are in `05_RAG_PIPELINE.md`; this document covers their shape, not their internals.

---

# 2. Sequence Diagrams

## 2.1 Upload Pipeline

```
Admin
  │
  ▼
Upload PDF/DOCX/PPTX ──▶ FastAPI ──▶ Store file (object storage)
                                        │
                                        ▼
                                  document_versions row
                                  created: status = draft
                                        │
                                        ▼
                                   ARQ job queued
                                        │
                                        ▼
                                  Docling parses
                              (structure-aware extraction)
                                        │
                                        ▼
                              Chunk (section/clause-aware)
                                        │
                                        ▼
                              Embed (BGE-M3: dense + sparse)
                                        │
                                        ▼
                              Store (pgvector: vector + sparsevec)
                                        │
                                        ▼
                              Admin confirms ──▶ Publish
                              (status: draft → active)
```

## 2.2 Query Pipeline

```
User
  │
  ▼
Question ──▶ FastAPI ──▶ Embed query (dense + sparse)
                              │
                              ▼
                      Hybrid Retrieval
                   (dense search ‖ sparse search)
                              │
                              ▼
                      Governance Filter
              (active-only, enforced in the same query
                — not a post-filter, see 04_DATABASE.md)
                              │
                              ▼
                       RRF Fusion
                              │
                              ▼
                         Reranking
                     (BGE-reranker-v2-m3)
                              │
                              ▼
                  Same-priority conflict check
                              │
                              ▼
                    Grounded Generation
                    (near-verbatim, cited)
                              │
                              ▼
                   Citation-backed Response
```

Concrete top-K numbers at each stage are specified in `05_RAG_PIPELINE.md` §Retrieval Pipeline Numbers, not duplicated here — this diagram shows shape, not tuning.

---

# 3. Component Responsibilities

## FastAPI

**Responsible for:** authentication/session validation, request routing, orchestrating calls to retrieval/generation/database, response formatting.
**Not responsible for:** retrieval logic, embedding generation, document parsing — these are invoked as services, not implemented inline in route handlers (see §6, Coding Standards).

## PostgreSQL + pgvector

**Responsible for:** relational governance metadata, vector storage and similarity search, enforcing the one-active-version constraint at the schema level.
**Not responsible for:** business logic (lifecycle transition rules live in the service layer, which then persists the result — the database enforces the *invariant*, not the *workflow*).

## Redis

**Responsible for:** ARQ job queue backing store, query/embedding response caching.
**Not responsible for:** durable state — nothing in Redis should be the sole copy of anything that matters (documents, governance status, audit log all live in Postgres).

## ARQ Workers

**Responsible for:** running the ingestion pipeline (parse → chunk → embed → index) asynchronously.
**Not responsible for:** serving user-facing queries — the query pipeline is synchronous and lives in the FastAPI request path (retrieval latency budget doesn't tolerate a queue hop).

## Docling

**Responsible for:** structure-aware document parsing (section/clause hierarchy extraction).
**Not responsible for:** chunking decisions (chunking logic consumes Docling's structural output but is a separate step — see `05_RAG_PIPELINE.md`) or embedding.

## Claude (Generation LLM)

**Responsible for:** transforming retrieved, reranked chunks into a grounded, near-verbatim response with citation markers.
**Not responsible for:** deciding what's true — it never operates without retrieved evidence in context, and its output is not trusted for any claim that doesn't map back to a specific chunk (PRD §3.6, §4.2).

---

# 4. Folder Structure

```
backend/
├── app/
│   ├── api/            # FastAPI routers — thin, delegate to services
│   ├── core/            # config, auth, shared utilities
│   ├── retrieval/        # hybrid search, RRF fusion, reranking
│   ├── governance/       # lifecycle transitions, retrieval-time filtering
│   ├── ingestion/        # parsing, chunking orchestration
│   ├── workers/          # ARQ job definitions
│   ├── models/           # ORM models (documents, document_versions, chunks, audit_log)
│   ├── repositories/     # data-access layer — the only place raw queries live
│   └── services/         # business logic — the only place repositories are called from
└── tests/
    ├── unit/
    ├── integration/
    ├── retrieval/
    └── evaluation/
```

---

# 5. Coding Standards

* Never call the database directly from an API route handler — routes call services, services call repositories.
* Never call the embedding model or reranker directly from an endpoint — retrieval logic lives in `app/retrieval/`, invoked as a service.
* Governance checks (lifecycle status) are never re-implemented ad hoc in a query — they go through the shared retrieval-layer filter (`app/governance/`) so there's exactly one place this logic can be gotten wrong, not several.
* Every state-changing service function that touches `document_versions.lifecycle_status` writes to `audit_log` in the same transaction (see `04_DATABASE.md`) — not as a separate, skippable step.

---

# 6. Configuration Philosophy

Everything tunable is an environment variable with a documented default — nothing is a magic number buried in code.

| Config | Env Variable | Default | Notes |
|---|---|---|---|
| Embedding model | `EMBEDDING_MODEL` | `BGE-M3` | Swappable per PRD §12 |
| Reranker model | `RERANKER_MODEL` | `BGE-reranker-v2-m3` | |
| Generation model | `GENERATION_MODEL` | *(unset — open decision, see `02_TRD.md` §11)* | |
| Dense top-K (pre-fusion) | `DENSE_TOP_K` | 100 | See `05_RAG_PIPELINE.md` |
| Sparse top-K (pre-fusion) | `SPARSE_TOP_K` | 100 | |
| RRF constant | `RRF_K` | 60 | Needs tuning against eval harness |
| Rerank candidate count | `RERANK_TOP_N` | 30 | |
| Final context size | `FINAL_TOP_K` | 5 | |
| Chunk max size (fallback only) | `CHUNK_MAX_TOKENS` | 512 | Structure-aware chunking is primary; this is a ceiling for oversized clauses only |
| Request timeout | `REQUEST_TIMEOUT_MS` | 10000 | |
| Redis URL | `REDIS_URL` | — | |
| Postgres DSN | `DATABASE_URL` | — | |

---

# 7. Observability

Retrieval-vs-grounding failure attribution (`02_TRD.md`, PRD §10.4) is only possible in production if pipeline stages are individually traceable, not just the final response:

* **Tracing** — OpenTelemetry spans around each stage (parse, chunk, embed, dense search, sparse search, fusion, governance filter, rerank, generation) so a slow or failing request is attributable to a specific stage.
* **Structured logging** — every query logs retrieved chunk IDs, fused/rerank scores, and which chunks were ultimately cited.
* **Metrics** — per-stage latency and production Recall@10 tracked over time, separate from the CI evaluation harness (`05_RAG_PIPELINE.md`) — real query patterns will drift from the fixed test set.

---

# 8. CI/CD

* Any pull request touching chunking, embedding, fusion, or reranking code triggers the evaluation harness automatically (`05_RAG_PIPELINE.md`) — a required check, not advisory.
* Standard pipeline: lint → type-check → unit tests → integration tests → evaluation harness (for retrieval-path changes only) → merge gate.
* Schema migrations run through a staging environment with representative data before production, given how much governance correctness depends on the constraints in `04_DATABASE.md`.

---

# 9. Deployment Topology

V1 targets a single institution — deliberately avoiding premature infrastructure complexity:

* **Dev** — Docker Compose (FastAPI, Postgres+pgvector, Redis, MinIO): one command, full local stack.
* **Production (V1 scale)** — a single well-specified VM or a lightweight PaaS (Fly.io, Railway); Kubernetes is not justified at single-institution scale and adds operational overhead with no corresponding benefit yet.
* **Revisit** container orchestration only when the multi-university scalability target becomes real — `institution_id` is reserved now (`04_DATABASE.md`) specifically so this can be deferred without a painful migration later.

---

# 10. API Surface (indicative)

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/v1/query` | POST | Submit a question, returns grounded answer + citations |
| `/api/v1/documents` | POST | Upload a new document (creates `draft` version) |
| `/api/v1/documents/{id}/publish` | POST | Transition `draft → active` |
| `/api/v1/documents/{id}/retire` | POST | Transition `active → retired` |
| `/api/v1/documents/{id}/versions` | GET | Full version history (audit view) |
| `/api/v1/documents/{id}/status` | GET | Ingestion/processing status |
| `/api/v1/audit-log` | GET | Admin-only audit trail query |

Standards governing these endpoints (auth, error format, versioning, pagination, idempotency) are specified in `02_TRD.md` §6, not repeated here.

---

# Changelog

**v1.0** — Split out of the monolithic TRD. Added Sequence Diagrams (§2), Component Responsibilities (§3), Folder Structure (§4), Coding Standards (§5), and Configuration Philosophy (§6) — none of which existed before this split. Observability, CI/CD, and Deployment Topology moved here from the prior monolithic TRD v1.1 unchanged in substance.

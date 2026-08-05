# Architecture Overview

This document describes the high-level architecture, pipeline flows, and component responsibilities of **CampusAtlas**.

---

## 1. High-Level Architecture

CampusAtlas separates operations into a synchronous user query pipeline (RAG path) and an asynchronous background ingestion pipeline (parsing, chunking, and embedding). Both pipelines interact with PostgreSQL (using `pgvector` for hybrid retrieval) and Redis (for task queuing and caching).

```mermaid
graph TD
    Client[Next.js Frontend] <--> API[FastAPI Gateway]
    API <--> DB[PostgreSQL 16 + pgvector]
    API -->|Queue Jobs| Redis[Redis Queue & Cache]
    Redis <--> Worker[ARQ Worker]
    Worker -->|Fetch Files| S3[MinIO / S3 Object Storage]
    Worker <--> DB
```

---

## 2. Component Directory

| Component | Responsibility |
| :--- | :--- |
| **FastAPI Backend** | serves REST endpoints, handles authentication, session validation, route limiters, and orchestrates the query path. |
| **Next.js Frontend** | acts as the consumer client, providing institutional search, query inputs, and administrative document status panels. |
| **PostgreSQL 16 + pgvector** | stores relational tables (metadata, logs, versions) and performs hybrid dense+sparse vector similarity searches. |
| **Redis 7 & ARQ** | manages background task execution queues (document processing, OCR, indexing) and caches transient sessions. |
| **S3 / MinIO** | acts as the durable storage for original uploaded PDFs, circulars, and textbooks. |

---

## 3. Asynchronous Ingestion Pipeline

When an administrator uploads a document, the ingestion pipeline processes it out-of-band via background workers:

```mermaid
sequenceDiagram
    autonumber
    actor Admin as Administrator
    participant API as FastAPI Gateway
    participant S3 as MinIO / S3
    participant DB as PostgreSQL
    participant Q as Redis Queue
    participant W as ARQ Worker

    Admin->>API: Upload Document (PDF/DOCX)
    API->>S3: Store Original File binary
    API->>DB: Insert document record (status = draft)
    API->>Q: Enqueue parsing & indexing job
    API-->>Admin: Return upload success & job tracking ID
    
    Note over W: Worker polls Redis Queue
    Q->>W: Fetch indexing job
    W->>S3: Pull original file binary
    W->>W: Parse structure via Docling
    W->>W: Structure-aware chunking
    W->>W: Generate embeddings (dense + sparse)
    W->>DB: Store embeddings in chunks (vector/sparsevec)
    W->>DB: Update document status (processed)
```

---

## 4. Query & RAG Pipeline

The RAG pipeline is designed to be **retrieval-first** and **governed**, ensuring that answers are generated strictly from currently active university documents:

```mermaid
sequenceDiagram
    autonumber
    actor User as University Student
    participant API as FastAPI Gateway
    participant DB as PostgreSQL (pgvector)
    participant LLM as Generator LLM (Claude)

    User->>API: Ask Question
    API->>API: Generate Dense & Sparse Query Vector (BGE-M3)
    
    rect rgb(240, 248, 255)
        Note over API,DB: Hybrid Search (Parallel Query)
        API->>DB: Dense Cosine Match (ordered by <=>)
        API->>DB: Sparse Inner Product Match (ordered by sparsevec)
        DB-->>API: Return Top-100 candidates (active versions only)
    end

    API->>API: Apply Reciprocal Rank Fusion (RRF) -> Top-30
    API->>API: Run BGE-Reranker-v2-m3 -> Top-5
    API->>API: Perform same-priority conflict check
    
    alt Relevance below minimum threshold
        API-->>User: Return "Information not found in the university database."
    else Chunks pass threshold
        API->>LLM: Pass question + Top-5 grounded chunks
        LLM->>LLM: Verify facts against context
        LLM-->>API: Return grounded response with citations
        API-->>User: Stream citation-backed response
    end
```

---

## 5. Directory Mapping

The codebase is organized into modules representing clear separation of concerns (Clean Architecture):

```text
backend/
├── app/
│   ├── api/            # API routers — thin, delegate to services
│   ├── core/           # Config, logging, auth, middleware
│   ├── db/             # SQLAlchemy engine, session pools, database migrations
│   ├── models/         # ORM models (documents, versions, chunks, logs)
│   ├── repositories/   # Data-access layer containing raw database queries
│   ├── services/       # Business logic (e.g. upload coordination, query routing)
│   ├── ingestion/      # Document parsing (Docling) and chunking pipelines
│   ├── retrieval/      # Dense, sparse, RRF, and reranker mechanics
│   ├── governance/     # Lifecycle state filters and validation rules
│   └── workers/        # Asynchronous job definitions (ARQ task handlers)
└── tests/              # Unit, integration, and RAG evaluation tests
```

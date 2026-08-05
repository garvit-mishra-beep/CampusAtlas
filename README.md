# CampusAtlas

<p align="center">
  <img src="https://via.placeholder.com/150x150.png?text=CampusAtlas" alt="CampusAtlas Logo" width="120" />
</p>

<p align="center">
  <b>AI-Powered Institutional Knowledge Retrieval Platform</b>
</p>

<p align="center">
  <a href="https://github.com/garvit-mishra-beep/CampusAtlas/actions"><img src="https://img.shields.io/badge/CI-passing-success.svg?style=flat&logo=github-actions&logoColor=white" alt="CI Status" /></a>
  <a href="https://python.org"><img src="https://img.shields.io/badge/python-3.11%20%7C%203.12-blue.svg" alt="Python Support" /></a>
  <a href="https://fastapi.tiangolo.com"><img src="https://img.shields.io/badge/FastAPI-0.104%2B-009688.svg?style=flat&logo=fastapi&logoColor=white" alt="FastAPI" /></a>
  <a href="https://nextjs.org"><img src="https://img.shields.io/badge/Next.js-15.0-black.svg?style=flat&logo=next.js&logoColor=white" alt="Next.js" /></a>
  <a href="https://postgresql.org"><img src="https://img.shields.io/badge/PostgreSQL-16-316192.svg?style=flat&logo=postgresql&logoColor=white" alt="PostgreSQL" /></a>
  <a href="https://docker.com"><img src="https://img.shields.io/badge/Docker-ready-2496ED.svg?style=flat&logo=docker&logoColor=white" alt="Docker Support" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green.svg" alt="License" /></a>
  <a href="https://github.com/garvit-mishra-beep/CampusAtlas"><img src="https://img.shields.io/badge/status-in%20development-orange.svg" alt="Development Stage" /></a>
  <a href="https://github.com/garvit-mishra-beep/CampusAtlas"><img src="https://img.shields.io/badge/Open%20Source-%E2%9D%A4-red.svg" alt="Open Source" /></a>
</p>

---

CampusAtlas is a retrieval-first, governed academic intelligence platform that provides university students and faculty members with citation-backed, reliable answers to administrative and regulatory questions. 

Unlike traditional open-ended AI models, CampusAtlas is designed to prevent hallucinations by extracting information **exclusively** from active, verified institutional documents, completely bypassing model memory speculation.

> **Status: Development Stage (Phase 1 — Foundation).** This repository is currently in the active development stage and contains the production-grade project foundation. The core web server, database migrations, configuration systems, caching layers, and front-end wrappers are implemented. Later phases will introduce the document parsing, embedding pipelines, rerankers, and large language model generation engines.

---

## 🧭 Key Features

- **Retrieval-First Grounding (The Golden Rule)**: Answers are generated strictly based on active database documents. If no relevant evidence exists, the system returns a standard: `"Information not found in the university knowledge base."`
- **Dense-Sparse Hybrid Search**: Parallel vector querying using dense cosine matching alongside sparse inner-product similarity (powered by BGE-M3 and pgvector 0.7.0).
- **Asynchronous Ingestion Workflows**: Document upload pipelines, structural parsing, section-aware chunking, and index updates handled out-of-band via Redis-backed ARQ workers.
- **Strict Document Governance**: Robust lifecycle states (`draft`, `active`, `superseded`, `retired`). Ensures only one version of any document is active, and superseded versions are never surfaced.
- **Auditable Log Trail**: Detailed, tamper-evident audit logs capturing every administration lifecycle transition and user query.
- **Micro-metrics & Observability**: Real-time performance tracking with OpenTelemetry tracing spans and Prometheus GPU queue depth monitoring.

---

## 🛠️ Technology Stack

| Component | Technology | Description |
| :--- | :--- | :--- |
| **Frontend UI** | Next.js 15, TypeScript, Tailwind | Modern single page application featuring client dashboard layouts and ask panels. |
| **Backend API** | FastAPI (async), Python 3.12 | High-performance async web framework utilizing dependency injection, Pydantic settings, and structured JSON logs. |
| **Relational Database** | PostgreSQL 16, pgvector 0.7 | Stores metadata, version catalogs, and chunk embedding vectors (`vector` and `sparsevec`). |
| **Job Queue & Cache** | Redis 7, ARQ | Controls background document indexing schedules and handles route rate-limiting. |
| **Object Store** | MinIO (AWS S3-compatible) | Holds raw uploaded circulars, guideline PDFs, and circular documents. |

---

## 📐 System Architecture

CampusAtlas divides operations between synchronous client query loops and asynchronous document indexing processes.

```mermaid
graph TD
    Client[Next.js Client] <--> API[FastAPI Web Server]
    API <--> Postgres[(PostgreSQL 16 + pgvector)]
    API -->|Enqueue Task| Redis[(Redis Job Queue)]
    Redis <--> Worker[ARQ Worker]
    Worker -->|Read/Write File| S3[(MinIO Object Storage)]
    Worker <--> Postgres
```

### Request Lifecycle Flow
```mermaid
sequenceDiagram
    autonumber
    Client->>API: POST /api/v1/query (user question)
    API->>API: Check rate limit & authenticate
    API->>API: Compute dense & sparse vectors
    API->>Postgres: Fetch chunks matching query + lifecycle_status = 'active'
    Postgres-->>API: Return dense + sparse top-100 items
    API->>API: Run Reciprocal Rank Fusion (RRF) -> Top-30
    API->>API: Run BGE-Reranker-v2-m3 -> Top-5
    API->>API: Perform same-priority conflict check
    API->>LLM (Claude): Generate answer with context
    LLM (Claude)-->>API: Grounded reply + citations
    API-->>Client: Stream SSE output (grounded answer + source references)
```

---

## 🗄️ Database & Governance Schema

The database model enforces document versioning, lifecycle transitions, and ownership constraints directly at the database engine level using indexes and foreign keys.

```mermaid
erDiagram
    documents ||--o{ document_versions : contains
    document_versions ||--o{ chunks : has
    users ||--o{ documents : creates
    users ||--o{ document_versions : uploads
    users ||--o{ audit_log : triggers
    
    documents {
        uuid id PK
        text title
        enum source_type
        int priority_tier
        uuid institution_id
        text department
        text language
        uuid created_by FK
        timestamp created_at
    }
    
    document_versions {
        uuid id PK
        uuid document_id FK
        int version_number
        enum lifecycle_status
        timestamp effective_date
        timestamp publication_date
        text file_path
        text checksum
        text raw_text
        uuid superseded_by FK
        uuid uploaded_by FK
        timestamp created_at
    }
    
    chunks {
        uuid id PK
        uuid document_version_id FK
        text section_path
        text section_heading
        text content
        int page_number
        vector dense_embedding
        sparsevec sparse_embedding
    }
    
    audit_log {
        uuid id PK
        uuid actor_id FK
        enum action
        uuid target_id
        jsonb metadata
        timestamp created_at
    }
```

---

## 📁 Repository Directory Structure

```text
CampusAtlas/
├── backend/            # FastAPI async web application
│   ├── app/            # Main application directory (routers, core, models, services)
│   ├── alembic/        # Relational database schema migrations
│   └── tests/          # Pytest suite (unit, integration, pipeline verification)
├── frontend/           # Next.js 15 web client
├── docs/               # Technical specifications and architecture guides
├── docker/             # Docker configuration files (Postgres init scripts)
├── scripts/            # Local developer tools and verification scripts
├── .github/            # GitHub Actions CI pipelines and issue/PR templates
├── docker-compose.yml   # Stack description for local dev services
└── README.md           # Project entrypoint index
```

---

## 🚀 Quickstart & Local Setup

### Running the Entire Stack via Docker

To launch all backend APIs, frontend clients, and supporting databases:
```bash
# Clone the repository
git clone https://github.com/garvit-mishra-beep/CampusAtlas.git
cd CampusAtlas

# Configure Environment Variables
cp .env.example .env

# Run Compose Stack
docker compose up -d --build
```
Once initialized, access:
- **FastAPI Documentation**: `http://localhost:8000/docs`
- **Next.js Frontend**: `http://localhost:3000`
- **MinIO Dashboard**: `http://localhost:9001` (login with `minioadmin` / `minioadmin`)

For detailed information on configuring individual local components (virtual environments, npm runs, database seeding), please read the **[Local Development Setup Guide (docs/setup.md)](docs/setup.md)**.

---

## 📡 API Overview

A summary of the primary endpoints exposed by the API gateway:

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/ready` | `GET` | Health check probe that checks DB, Redis, and MinIO connectivity. |
| `/api/v1/query` | `POST` | Processes a student's natural language question and returns streamed, citation-backed answers. |
| `/api/v1/documents` | `POST` | Uploads a new PDF/circular, queuing it for parsing and indexing. |
| `/api/v1/documents/{id}/publish` | `POST` | Promotes a draft version of a document to the active state. |
| `/api/v1/documents/{id}/retire` | `POST` | Retires active versions to prevent inclusion in queries. |

Full specifications and example JSON payloads are detailed in the **[API Reference (docs/api.md)](docs/api.md)**.

---

## 🛡️ Security & Performance Guardrails

- **Zero-Speculation Grounding**: If the reranked chunks fall below a minimum relevance threshold, the system immediately returns a standard ungrounded warning response rather than guessing.
- **SQL-Level Tenancy Rules**: Multi-tenancy filtering (e.g. `institution_id`) is enforced directly inside index-level postgres SQL joins, preventing data leakage.
- **RRF & Rerank Funneling**: High-scale pipelines restrict candidate chunks (Top-100 Dense & Sparse ➔ Top-30 RRF ➔ Top-5 Rerank ➔ LLM) to minimize generation costs and maintain latency under **3.0s** P95.

---

## 🔮 Future Roadmap

- **Phase 2 (Ingestion Engines)**: Integrate Docling parser and BGE-M3 embeddings.
- **Phase 3 (Hybrid Search)**: Implement pgvector RRF queries.
- **Phase 4 (Reranking & Gen)**: Connect reranker engine and enable streamed LLM answers.
- **Phase 5 (Multi-Tenancy)**: Enable dynamic tenant switches for multi-university scalability.

---

## 🤝 Contributing

Contributions are welcome! Please follow our **[Contributing Guidelines (docs/contributing.md)](docs/contributing.md)**. All commits must adhere to the Conventional Commits specification, and branches must pass CI checks prior to merging.

---

## 📄 License

This project is licensed under the MIT License. See the **[LICENSE](LICENSE)** file for details.

---

## 👤 Author & Maintainers

- **Garvit Mishra** — Lead Engineer & Open Source Maintainer — [GitHub Profile](https://github.com/garvit-mishra-beep)

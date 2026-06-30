import os

# Define all 45 documentation files and their content templates

DOCS_DATA = {}

# 1. README.md
DOCS_DATA["README.md"] = """# SLM (Student Learning Machine)

[![CI Status](https://img.shields.io/badge/CI-passing-brightgreen)](#)
[![License](https://img.shields.io/badge/license-institutional-blue)](#)

SLM is a retrieval-first academic knowledge platform built specifically for university campus deployments. 

SLM acts as a strict institutional knowledge layer. By design, if an answer cannot be grounded directly in the university's indexed documents, it will never speculate or fall back on model general knowledge.

## Quickstart

### Prerequisites
- Docker & Docker Compose (v2.20+)
- Python 3.11+
- Node.js 18+

### Setup Environment
```bash
cp .env.example .env
# Fill in required API keys (vLLM endpoint, Temporal, Qdrant keys)
```

### Launch Services
```bash
docker compose up -d
```

### Run Migrations & Seed
```bash
docker compose exec backend alembic upgrade head
docker compose exec backend python scripts/seed_data.py
```

## Documentation Registry

Detailed specifications are organized in the following files:

- **Product & Architecture**:
  - [PRD.md](PRD.md): Product requirements document and MVP scope.
  - [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md): Canonical product narrative and vision.
  - [TECH_SPEC.md](TECH_SPEC.md): Technical architecture and end-to-end data flows.
  - [SCHEMA.md](SCHEMA.md): Database layouts (PostgreSQL and Qdrant payloads).
  - [API.md](API.md): OpenAPI REST endpoints reference.
  - [GRAPH_TOPOLOGY.md](GRAPH_TOPOLOGY.md): Structural data pipeline DAGs (no LangGraph).
- **Core Engineering Specs**:
  - [MODEL_REGISTRY.md](MODEL_REGISTRY.md): Active AI/ML models in production.
  - [ENV.md](ENV.md): Environment variables schema.
  - [PROMPTS.md](PROMPTS.md): Constrained prompting templates.
  - [HALLUCINATION_GUARD.md](HALLUCINATION_GUARD.md): Concurrent per-sentence entailment checking.
  - [AGENT_ROLES.md](AGENT_ROLES.md): Pipeline service boundaries (no agent frameworks).
  - [AGENT_PROMPTS.md](AGENT_PROMPTS.md): Pipeline prompt contracts.
  - [AGENT_MEMORY.md](AGENT_MEMORY.md): Session context caching.
- **Operations & SRE**:
  - [SETUP.md](SETUP.md): Local environment setup and seeding.
  - [DEPLOYMENT.md](DEPLOYMENT.md): ECS Fargate and Qdrant cluster topology.
  - [OBSERVABILITY.md](OBSERVABILITY.md): Prometheus alerts, GPU metrics, Sentry error logs.
  - [PERFORMANCE.md](PERFORMANCE.md): Latency budgets (<5 seconds target).
  - [INCIDENT_RUNBOOK.md](INCIDENT_RUNBOOK.md): SRE mitigation steps.
  - [CHAOS_ENGINEERING.md](CHAOS_ENGINEERING.md): Resilience tests.
- **Governance & Security**:
  - [SECURITY.md](SECURITY.md): Auth model, path-traversal safeguards, role filters.
  - [GOVERNANCE.md](GOVERNANCE.md): Institutional document approval gates.
  - [DATA_PRIVACY.md](DATA_PRIVACY.md): Student PII handling and GDPR/FERPA guidelines.
  - [DATA_POISONING.md](DATA_POISONING.md): Document ingestion threat model.
  - [MULTI_TENANCY.md](MULTI_TENANCY.md): Row/payload-level department filtering.
  - [AUDIT.md](AUDIT.md): Compliance audit logs.
- **Developer Guidelines**:
  - [CLAUDE.md](CLAUDE.md): Instructions for AI coding assistants.
  - [CONVENTIONS.md](CONVENTIONS.md): Coding rules, commits, and linters.
  - [DX.md](DX.md): DX tooling and hot-reloads.
  - [TESTING.md](TESTING.md): Testing matrix (unit, integration, Locust).
  - [PROMPT_REGRESSION.md](PROMPT_REGRESSION.md): Prompt version evaluation pipelines.
  - [CHANGELOG.md](CHANGELOG.md): Project modification log.
  - [ONBOARDING.md](ONBOARDING.md): New engineer ramp-up guide.
  - [ARCHAEOLOGY.md](ARCHAEOLOGY.md): Design records.
  - [DECISIONS.md](DECISIONS.md): Architectural Decision Records (ADRs).
- **Compliance & Product Legal**:
  - [FAQ.md](FAQ.md): Common developer and institutional questions.
  - [GLOSSARY.md](GLOSSARY.md): System terminology definitions.
  - [ROADMAP.md](ROADMAP.md): Phase 1 to Phase 3 roadmap features.
  - [PRICING.md](PRICING.md): Hosting and licensing cost models.
  - [TERMS_OF_USE.md](TERMS_OF_USE.md): Institutional usage policies.
  - [COMPLIANCE.md](COMPLIANCE.md): Accessibility and FERPA mappings.
  - [MARKETPLACE.md](MARKETPLACE.md): Third-party publisher textbook integrations.
  - [BUGS.md](BUGS.md): Log of known system bugs.
  - [LOCAL_LLM_SETUP.md](LOCAL_LLM_SETUP.md): Running inference locally.
"""

# 2. PRD.md
DOCS_DATA["PRD.md"] = """# Product Requirements Document (PRD)

## 1. Problem Statement
University students face fragmented access to learning materials, university regulations, and syllabus outlines. Existing generic LLM tools are highly prone to hallucinating facts, which leads to academic errors and administrative violations.

## 2. Product Vision
SLM (Student Learning Machine) is a retrieval-first academic knowledge platform that acts as a secure, institutional information layer.

## 3. Product Persona
- **Undergraduate Students**: Seeking course notes Q&A, exam preparations, and practice problems.
- **Graduate Students**: Referencing official degree regulations, thesis guidelines, and external literature.
- **Faculty / Admin**: Overseeing course directories, policy guidelines, and student study templates.

## 4. Product Domains
- **Learning Assistant**: Course content Q&A derived from course notes, slides, and syllabus outlines.
- **Campus Knowledge Assistant**: Official policy manuals, campus handbook rules, and administrative steps.
- **Academic Productivity Assistant**: Generator for study plans, revision schedules, and practice questions.

## 5. MVP Scope Boundaries

| Feature Category | In Scope (MVP) | Out of Scope (MVP) |
|---|---|---|
| **Auth** | JWT, bcrypt, path-safe folders | SSO, LDAP, MFA |
| **Ingestion** | Marker (PDF), Unstructured (DOCX/TXT) | LangGraph, Autonomous workflows, URL scraping |
| **Search** | Dense + Sparse (BM25) RRF | Knowledge Graphs, Semantic search over external web |
| **Citations** | Inline name, page, and section sync | Automatic OCR Correction, PDF writing |
| **Hallucination** | Sentence-level entailment checking | LLM multi-pass verification auditor |

## 6. Success Metrics
- **Performance**: End-to-end latency < 5.0 seconds (p95).
- **Grounding Rate**: 100% of generated facts must correspond to indexed citations.
- **Reliability**: 99.9% API availability.

## 7. The Golden Rule
> [!IMPORTANT]
> If evidence does not exist in the indexed knowledge base, the system MUST return the exact string:
> `"Information not found in the university knowledge base."`
> Under no circumstances may the system paraphrase this message or output model general knowledge.
"""

# 3. TECH_SPEC.md
DOCS_DATA["TECH_SPEC.md"] = """# Technical Specification

## 1. System Architecture Diagram

```
+-------------------------------------------------------------+
|                     Next.js 14 Frontend                     |
+-------------------------------------------------------------+
                              | HTTPS
                              v
+-------------------------------------------------------------+
|                FastAPI Backend (Async API)                  |
+-------------------------------------------------------------+
     |                    |                      |
     | PostgreSQL 16      | Redis                | Temporal.io Trigger
     v                    v                      v
+------------+       +-----------+       +--------------------+
| Relational |       | Caching & |       | Ingestion Workflow |
|    DB      |       |  Queues   |       |   (Temporal.io)    |
+------------+       +-----------+       +--------------------+
                                                 |
                                                 v
                                         +--------------------+
                                         | Ingestion Workers  |
                                         | (Marker/Unstruct)  |
                                         +--------------------+
                                                 |
                                                 v
                                         +--------------------+
                                         | Qdrant DB (Vector) |
                                         +--------------------+
```

## 2. Ingestion Pipeline Data Flow
1. **Upload**: User uploads a document (PDF, DOCX, TXT) via the Next.js frontend to FastAPI.
2. **Persistence**: FastAPI writes document metadata to PostgreSQL and uploads raw bytes to AWS S3.
3. **Temporal Trigger**: FastAPI triggers a Temporal workflow:
   - **Parse**: Marker (layout-aware parsing for PDFs) or Unstructured (for DOCX/TXT) extracts text, structures, and tables.
   - **Chunk**: Structural-semantic hybrid chunking creates chunks of 512 tokens (600 max) with 15% sentence-aligned overlap.
   - **Embed**: BAAI/bge-large-en-v1.5 embedding model encodes text chunks.
   - **Upsert**: Vectors and metadata payloads are upserted into Qdrant.

## 3. Query Pipeline Data Flow
1. **Query Input**: Student submits a query.
2. **Intent Classification**: Classifier verifies domain (Learning vs. Campus vs. Productivity).
3. **Retrieval**:
   - Qdrant queries dense vector space.
   - Sparse search queries index via BM25 payload filters.
   - Server-side Reciprocal Rank Fusion (RRF) merges results.
4. **Reranking**: BAAI/bge-reranker-v2-m3 scores and cuts context down to top 5 chunks.
5. **Generation**: Prompt and contexts are sent to vLLM (Qwen2.5-14B-Instruct) for streaming output.
6. **Hallucination Verification**: Concurrent sentence entailment checker runs against context. If a sentence fails entailment, it is blocked or corrected before output.

For detail on database layouts and prompt templates, refer to [SCHEMA.md](SCHEMA.md) and [PROMPTS.md](PROMPTS.md).
"""

# 4. SCHEMA.md
DOCS_DATA["SCHEMA.md"] = """# Database Schemas

## 1. PostgreSQL Relational Schema

### Users Table
```sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL CHECK (role IN ('student', 'faculty', 'admin')),
    department VARCHAR(100) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_users_username ON users(username);
```

### Documents Table
```sql
CREATE TABLE documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    file_path VARCHAR(512) NOT NULL,
    tier_level INT NOT NULL CHECK (tier_level IN (1, 2, 3)),
    department VARCHAR(100) NOT NULL,
    checksum VARCHAR(64) UNIQUE NOT NULL,
    uploaded_by UUID REFERENCES users(id),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_documents_tier_dept ON documents(tier_level, department);
```

### Usage Events Table
```sql
CREATE TABLE usage_events (
    id BIGSERIAL PRIMARY KEY,
    user_id UUID REFERENCES users(id),
    event_type VARCHAR(100) NOT NULL,
    query_text TEXT,
    response_text TEXT,
    latency_ms INT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_usage_events_created_at ON usage_events(created_at);
```

## 2. Qdrant Payload Schema

Every vector upserted to the Qdrant `university_knowledge` collection contains the following payload format:

| Key | Type | Purpose | Index |
|---|---|---|---|
| `document_id` | `keyword` | Matches database document table reference | Yes |
| `document_name` | `text` | File origin reference | No |
| `page_number` | `integer` | Page coordinate for inline citations | No |
| `section_heading`| `text` | Header mapping | No |
| `chunk_type` | `keyword` | Marks standard text vs extraction types (`text`, `table`) | Yes |
| `tier_level` | `integer` | Governance access restriction (1, 2, 3) | Yes |
| `department` | `keyword` | University department owner | Yes |
| `checksum` | `keyword` | Content integrity checksum | Yes |
| `uploaded_by` | `keyword` | Uploader user UUID | No |
| `updated_at` | `keyword` | ISO Timestamp | No |
| `language` | `keyword` | Locale code | No |
| `embedding_model`| `keyword` | Identifies embedding model version | Yes |
"""

# 5. ENV.md
DOCS_DATA["ENV.md"] = """# Environment Variables

This document defines the configuration schema for the SLM deployment.

## 1. Backend Core API Configuration
- `SLM_ENVIRONMENT`: Deployment tier (`development`, `staging`, `production`). Default: `development`.
- `SLM_SECRET_KEY`: Long random hex string used to sign JWT cookies. **Required**.
- `JWT_ALGORITHM`: Signature verification algorithm. Default: `HS256`.
- `DATABASE_URL`: PostgreSQL connection string. Example: `postgresql://postgres:postgres@db:5432/slm_db`. **Required**.
- `REDIS_URL`: Redis caching endpoint. Example: `redis://redis:6379/0`. **Required**.
- `CORS_ORIGINS`: JSON-serialized list of frontend origins allowed. Example: `["http://localhost:3000"]`.

## 2. Ingestion & Retrieval Services
- `QDRANT_HOST`: Hostname of the Qdrant vector database. Default: `qdrant`.
- `QDRANT_PORT`: Port of the Qdrant instance. Default: `6333`.
- `QDRANT_API_KEY`: Authentication key for Qdrant Cloud/Cluster. Optional in dev.
- `TEMPORAL_HOST`: Hostname of the Temporal orchestration engine. Default: `temporal`.
- `TEMPORAL_PORT`: Port of the Temporal server. Default: `7233`.

## 3. Model Server Integration
- `VLLM_API_URL`: Fully qualified endpoint of the vLLM container server. Example: `http://vllm-service:8000/v1`. **Required**.
- `RERANKER_ENDPOINT`: Inference URL for the Cross-Encoder model. Example: `http://reranker-service:8001/predict`. **Required**.
- `EMBEDDING_MODEL_PATH`: Directory containing the embedding checkpoint. Default: `BAAI/bge-large-en-v1.5`.

## 4. Monitoring & Alerting
- `SENTRY_DSN`: Error logging endpoint URL. Optional.
- `PROMETHEUS_METRICS_PORT`: Exporter port. Default: `9100`.
"""

# 6. CLAUDE.md
DOCS_DATA["CLAUDE.md"] = """# Instructions for AI Coding Agents (CLAUDE.md)

Welcome, agent. When working on the SLM codebase, you must adhere strictly to these rules.

## 1. Repository Directory Structure
- `backend/`: FastAPI core REST server, routers, database repository abstractions.
- `frontend/`: Next.js 14 client, state logic (Zustand), UI primitives.
- `ingestion/`: Temporal.io workflow definitions and document parsing workers.
- `infra/`: AWS ECS task definitions, Nginx setups, Qdrant cluster manifests.

## 2. Critical Constraints
- **The Golden Rule**: Grounding logic is absolute. Ungrounded answers must return the exact string:
  `"Information not found in the university knowledge base."`
  Do not rewrite, truncate, or dynamically generate alternative responses.
- **No Agent Frameworks**: Banned dependencies include LangChain and LangGraph. Ensure all prompt formatting, LiteLLM integrations, and pipeline logic use raw SDK calls.
- **Protected Files**: Do not modify db migrations in `backend/migrations/` or prompt contracts in `PROMPTS.md` without explicit permission.

## 3. Coding Style
Ensure all Python code uses strict type hints and complies with formatting rules defined in [CONVENTIONS.md](CONVENTIONS.md).
"""

# 7. PROJECT_CONTEXT.md
DOCS_DATA["PROJECT_CONTEXT.md"] = """# Canonical Project Narrative: Project Context

## 1. Core Vision & Mission
SLM (Student Learning Machine) is designed as a secure institutional information layer. It replaces generic, hallucination-prone AI models with a strictly grounded, local, retrieval-first engine.

## 2. Institutional Content Governance Tiers
SLM organizes information into three distinct clearance levels:

- **Tier 1: Official Institutional Sources**
  * *Content*: University guidelines, student handbook, official course catalogs, exam procedures.
  * *Authority*: Changes must go through a formal administrative review.
- **Tier 2: Faculty/Course Materials**
  * *Content*: Lecture slides, faculty notes, problem sets, recommended syllabus definitions.
  * *Authority*: Owned and uploaded directly by department professors.
- **Tier 3: Reference/External Materials**
  * *Content*: Academic textbooks, peer-reviewed articles, external reference materials.
  * *Authority*: Accessible to augment student reading but weighted lower in search pipelines.

## 3. Strict Anti-Hallucination Policy
SLM assumes all general knowledge contained inside LLM parameters is potentially hallucinated. The platform implements a rigorous, two-pass retrieval architecture:
1. **First-Pass**: Restricts prompts to literal contexts retrieved from indexed university files.
2. **Second-Pass**: Simultaneously runs a sentence-level entailment classifier during the response stream. If any output statement is ungrounded in the context, it is intercepted and suppressed.

If there is no grounding context, the system returns:
`"Information not found in the university knowledge base."`
"""

# 8. CONVENTIONS.md
DOCS_DATA["CONVENTIONS.md"] = """# Coding Conventions

## 1. Code Style
- **Python**:
  - Enforced using `ruff` and `black`.
  - Type hints are mandatory on all function declarations.
  - Async/await should be used on all standard HTTP routing paths.
- **TypeScript**:
  - Enforced using `eslint` and `prettier`.
  - Project configuration requires `strict: true`.

## 2. Naming Conventions
- **Qdrant Collections**: Lowercase snake_case, versioned. Example: `university_knowledge_v1`.
- **Temporal Task Queues**: Uppercase snake_case. Example: `INGESTION_TASK_QUEUE`.
- **Relational Tables**: Lowercase plural snake_case. Example: `usage_events`.

## 3. Commit Guidelines
Commits must follow the Conventional Commits specification:
`feat(ingestion): add unstructured pptx parser support`
`fix(auth): sanitize filepath inputs against path traversal`

## 4. Branch Management
- Development happens on `main`.
- Feature branches branch from `main` as `feature/description` and merge via PRs.
"""

# 9. PROMPTS.md
DOCS_DATA["PROMPTS.md"] = """# Canonical Prompt Registry

## 1. Grounding-Constrained Answer Prompt (Generation)
- **Version**: `generation_v1.0`
- **Model Target**: `Qwen2.5-14B-Instruct`
- **Template**:
```
System: You are a strict academic information portal. You must answer the user's question using ONLY the facts explicitly provided in the retrieved sources listed below.
If the retrieved sources do not contain sufficient evidence to answer the question, or if there is no context available, you MUST respond with this exact sentence:
"Information not found in the university knowledge base."
Do not speculate, assume, or expand. Cite inline using [Document: filename | Page: page_num | Section: section_name].

Sources:
{sources_context}

User: {user_query}
```

## 2. Query-Expansion Prompt
- **Version**: `query_expansion_v1.0`
- **Model Target**: `Llama-3.1-8B-Instruct`
- **Template**:
```
System: You are an academic search optimizer. Expand the student query into key search terms (dense and sparse equivalents). Do not write sentences. Output key words separated by spaces.
User: {user_query}
```

## 3. Sentence-Level Entailment Check Prompt
- **Version**: `entailment_v1.0`
- **Model Target**: `Llama-3.1-8B-Instruct`
- **Template**:
```
System: Classify if the Premise contradicts, entails, or is neutral relative to the Context.
Context:
{sources_context}

Premise:
{generated_sentence}

Classification (entails/contradicts/neutral):
```
"""

# 10. DECISIONS.md
DOCS_DATA["DECISIONS.md"] = """# Architecture Decision Records (ADRs)

## ADR 001: Choice of Qdrant for Hybrid Search & Payload Filtering
- **Context**: The product requires strict institutional governance checks. We must partition documents by departments and tiers in a single low-latency round-trip.
- **Decision**: Adopt Qdrant. It offers native dense vector search alongside payload filters (`tier_level`, `department`) and sparse search support.
- **Consequences**: Avoids complex cross-database joins and keeps latency < 100ms.

## ADR 002: vLLM serving Qwen2.5-14B-Instruct
- **Context**: Low latency (<5s end-to-end) and continuous batching are required under concurrent class loads.
- **Decision**: Serve Qwen2.5-14B-Instruct using vLLM, deploying autoscaling GPU nodes on Modal/Baseten.
- **Consequences**: Efficient memory usage (PagedAttention) and scale-to-zero capabilities.

## ADR 003: Native SDKs + LiteLLM over LangChain
- **Context**: LangChain introduces high abstraction overhead, causing latency drops and debug complexity.
- **Decision**: Use native SDKs for Qdrant and Temporal, combined with LiteLLM for routing queries to LLM backends.
- **Consequences**: Simplifies control paths and keeps memory footprints small.

## ADR 004: Temporal.io for Ingestion Orchestration
- **Context**: Document parsing (using Marker and OCR) is slow and prone to task worker timeouts.
- **Decision**: Deploy Temporal.io workflows to orchestrate parsing, chunking, and vector indexing.
- **Consequences**: Out-of-the-box support for retries, step timeouts, and persistent status tracking.

## ADR 005: Concurrent Sentence Entailment Checker
- **Context**: A full LLM second-pass audit of answers introduces 2.0s+ of latency, breaching the 5s target.
- **Decision**: Execute concurrent sentence-level entailment classification alongside stream generation.
- **Consequences**: Retains the streaming experience while offering strong hallucination prevention.
"""

# 11. AGENT_ROLES.md
DOCS_DATA["AGENT_ROLES.md"] = """# Pipeline Service Roles (Not Autonomous Agents)

> [!NOTE]
> **MVP Design Constraint**: The SLM system explicitly excludes autonomous agents, LangGraph workflows, or self-correcting agent chains. 
> The terms below represent static service pipeline roles within our retrieval-generation architecture.

## 1. Ingestion Worker
- **Responsibility**: Processes uploaded files, performs structural parsing, splits files into chunks, and extracts tables.
- **Contract**:
  * *Input*: File UUID, bucket URL.
  * *Output*: List of structured text chunks with metadata payloads.

## 2. Retrieval Service
- **Responsibility**: Queries Qdrant dense/sparse indices and applies governance filter payloads.
- **Contract**:
  * *Input*: Query vector, sparse token vector, `tier_level` filter, `department` filter.
  * *Output*: Fused top 20 candidate document chunks.

## 3. Reranker Service
- **Responsibility**: Re-scores top candidates using a cross-encoder model.
- **Contract**:
  * *Input*: Student query, list of 20 text chunks.
  * *Output*: Re-ordered top 5 chunks.

## 4. Generation Service
- **Responsibility**: Calls vLLM endpoint using LiteLLM to stream the grounded response context.
- **Contract**:
  * *Input*: Grounding prompt template, user query, top 5 context chunks.
  * *Output*: Token stream.

## 5. Entailment Checker
- **Responsibility**: Checks if sentences in the generated stream are supported by context.
- **Contract**:
  * *Input*: Source context text, generated sentence.
  * *Output*: Entailment classification (`entails` | `contradicts` | `neutral`).
"""

# 12. AGENT_PROMPTS.md
DOCS_DATA["AGENT_PROMPTS.md"] = """# Service-Level Prompt Contracts

This document contains the prompt models used by specific pipeline roles.

## 1. Intent Classifier Stage
- **Input JSON**:
```json
{
  "query": "Is the student lounge open on weekends?"
}
```
- **Prompt**:
```
System: Classify the user query into one of three domains: 'learning_qa', 'campus_info', or 'productivity'.
Query: {query}
Class:
```
- **Output JSON**:
```json
{
  "class": "campus_info"
}
```

## 2. Reranker Score Formatting
- **Input Text**:
  - Query: "What is the policy on plagiarism?"
  - Doc Chunk: "Section 4.1: Academic integrity policies..."
- **Format**:
  Sent directly as sequence pairs `[Query, Text]` to the cross-encoder inference API.
- **Output JSON**:
```json
{
  "relevance_score": 0.942
}
```
"""

# 13. MODEL_REGISTRY.md
DOCS_DATA["MODEL_REGISTRY.md"] = """# Active Model Registry

The following models are used in the SLM production query and ingestion pipelines:

| Model ID | Version / Checkpoint | Role | serving Layer | Context Window | HW Requirement | Fallback Model |
|---|---|---|---|---|---|---|
| **`bge-large-en-v1.5`** | `BAAI/bge-large-en-v1.5` | Dense Embedding | sentence-transformers | 512 | CPU / Single T4 | None |
| **`bge-reranker-v2-m3`** | `BAAI/bge-reranker-v2-m3` | Reranker (Cross-Encoder) | TEI / Custom | 8192 | 1x Nvidia T4 | None |
| **`Qwen2.5-14B-Instruct`** | `qwen/Qwen2.5-14B-Instruct` | Primary Generation | vLLM / Modal | 32768 | 1x A100 (40GB) | Llama-3.1-8B-Instruct |
| **`Llama-3.1-8B-Instruct`** | `meta/Llama-3.1-8B-Instruct` | Fallback / Entailment check | vLLM / Baseten | 131072 | 1x Nvidia A10G | None |

## Upgrade / Deprecation Policy
1. Models are updated only after passing the automated validation suite defined in [PROMPT_REGRESSION.md](PROMPT_REGRESSION.md).
2. The old model server must run concurrently for 7 days during deployment to allow seamless rollout.
"""

# 14. HALLUCINATION_GUARD.md
DOCS_DATA["HALLUCINATION_GUARD.md"] = """# Hallucination Guard Specifications

## 1. Retrieval-First Enforcement
Generative answers are blocked from containing assumptions. The system prompt restricts model output to the provided context.

## 2. The Golden Rule
If the retrieved context list is empty, or if the reranker score falls below a threshold of `0.35`, the system immediately returns:
`"Information not found in the university knowledge base."`

## 3. Concurrent Per-Sentence Entailment Checks
To prevent slow sequential validation blocks on streamed answers:

```
[vLLM Response Stream] ----> Sentence Buffer ----> [Sentence Extracted]
                                                         |
                                 +-----------------------+-----------------------+
                                 | (Runs concurrently with streaming generation) |
                                 v                                               v
                      [Entailment Model Call 1]                       [Entailment Model Call 2]
                                 |                                               |
                                 v                                               v
                        {Contradicts/Neutral}                                {Entails}
                                 |                                               |
                                 v                                               v
                       [Block output / Stream                         [Send sentence to client]
                        Golden Rule String]
```

If the sentence returns `contradicts` or `neutral` against the retrieved context, the stream is halted and the output is overwritten with the Golden Rule message.
"""

# 15. AGENT_MEMORY.md
DOCS_DATA["AGENT_MEMORY.md"] = """# Session & Context State Management

> [!NOTE]
> **MVP Limitation**: SLM does not use persistent agent memory or long-term vector profiles of user behavior. All memory is scoped strictly to active Redis-based session caching.

## 1. Session Cache Structure
Every chat session stores the following key-value data structure in Redis:

```json
{
  "session_id": "uuid-1234",
  "active_subject": "PHYS_101",
  "department": "Physics",
  "history": [
    {
      "role": "user",
      "content": "When is the mid-term exam?"
    },
    {
      "role": "assistant",
      "content": "The mid-term is on Oct 14th in Room 302 [Document: syllabus.pdf]."
    }
  ],
  "last_retrieved_sources": [
    {
      "doc_name": "syllabus.pdf",
      "page": 2,
      "checksum": "abcde12345"
    }
  ]
}
```

## 2. TTL (Time-To-Live) Policy
- Session contexts are stored in Redis with a TTL of **2 hours** since the last activity.
- Anonymous queries (not tied to a session ID) have a TTL of **0**.
- Users can request session clearing at any time via `DELETE /api/v1/sessions/{id}`.
"""

# 16. PROMPT_REGRESSION.md
DOCS_DATA["PROMPT_REGRESSION.md"] = """# Prompt Regression Testing

To prevent prompt drift or degradation of generation quality when editing system instruction templates:

## 1. Golden Evaluation Dataset
The repository maintains an evaluation set in `backend/tests/eval_dataset.json` with 150 test queries across domains:
- **Questions**: Core questions that map to seeded institutional documents.
- **Expected Citations**: File names and page references.
- **Grounding Target**: Verifiable answer outputs.

## 2. Automated Validation Parameters
When a developer modifies [PROMPTS.md](PROMPTS.md), a regression script executes the following validations:

```bash
python scripts/evaluate_prompts.py --prompt-version generation_v1.1
```

The script evaluates:
- **Grounding Rate**: Proportion of answers that return citation blocks. (Target: >95%).
- **Golden Rule Adherence**: Ensuring empty retrievals correctly return `"Information not found in the university knowledge base."` (Target: 100%).
- **Entailment Accuracy**: Ensuring the model does not fail entailment checks. (Target: 100%).
"""

# 17. GRAPH_TOPOLOGY.md
DOCS_DATA["GRAPH_TOPOLOGY.md"] = """# Data Pipeline Topologies (DAGs)

> [!IMPORTANT]
> **Orchestration Clarification**: SLM does not use LangGraph or runtime knowledge graphs. 
> The diagrams below depict standard sequential pipeline DAGs (directed acyclic graphs) executed by FastAPI and Temporal.

## 1. Ingestion DAG (Temporal.io workflow steps)
```
[Document Uploaded]
       |
       v
[Save Metadata to Postgres & upload to S3]
       |
       v
[Trigger Temporal Ingestion Workflow]
       |
       +-------------------+-------------------+
       |                                       |
       v (PDF)                                 v (DOCX/TXT)
[Marker Parser Worker]                [Unstructured Parser Worker]
       |                                       |
       +-------------------+-------------------+
                           |
                           v
              [Structural-Semantic Chunker]
                           |
                           v
             [BAAI/bge-large-en-v1.5 Embedding]
                           |
                           v
                [Qdrant Index Upsert]
```

## 2. Query Pipeline DAG (FastAPI query route)
```
[Student Query]
       |
       v
[Intent Classifier]
       |
[Retrieve: Dense (Qdrant) + Sparse (BM25)]
       |
[Reciprocal Rank Fusion (RRF)]
       |
[Reranker (BGE Reranker v2)] ---> Check Score > 0.35?
       |                                |
       + (Yes)                          + (No) ----> [Golden Rule Error]
       v                                                     |
[LiteLLM / vLLM Stream]                                      v
       |                                        "Information not found..."
[Concurrent Entailment check]
       |
[Streamed Answer to Client]
```
"""

# 18. SETUP.md
DOCS_DATA["SETUP.md"] = """# Local Dev Environment Setup

Follow these steps to set up a local development environment.

## 1. Prerequisites
- Docker Compose (v2.20+)
- Python 3.11+
- Node.js 18+ (npm or yarn)

## 2. Step-by-Step Installation

### Step A: Clone the Repository & Configure Env
```bash
git clone https://github.com/itm-university/slm.git
cd slm
cp .env.example .env
```

### Step B: Launch Infrastructure Containers
```bash
docker compose up -d postgres redis qdrant temporal
```

### Step C: Install Backend Dependencies & Run Migrations
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: .\\venv\\Scripts\\activate
pip install -r requirements.txt
alembic upgrade head
```

### Step D: Seed Database
This populates the database and indexes mock course syllabus documents.
```bash
python scripts/seed_data.py
```

### Step E: Launch Frontend Client
```bash
cd ../frontend
npm install
npm run dev
```

The frontend will run at `http://localhost:3000`. You can execute test queries via the user interface.
"""

# 19. API.md
DOCS_DATA["API.md"] = """# REST API Specifications

## 1. Authentication Endpoints

### `POST /api/v1/auth/login`
- **Request Body**:
```json
{
  "username": "student_user",
  "password": "SecurePassword123"
}
```
- **Response**:
```json
{
  "access_token": "jwt_token_here",
  "refresh_token": "jwt_refresh_token_here",
  "token_type": "bearer"
}
```

## 2. Ingestion Endpoints

### `POST /api/v1/documents/upload`
- **Form Data**:
  - `file`: Raw binary file (PDF/DOCX/TXT).
  - `tier_level`: `1` (Institutional), `2` (Course), or `3` (Reference).
  - `department`: e.g. `"Physics"`.
- **Response**:
```json
{
  "document_id": "uuid-4567",
  "status": "queued",
  "workflow_id": "temporal-workflow-789"
}
```

## 3. Query Endpoints

### `POST /api/v1/query`
- **Request Body**:
```json
{
  "query": "What is the policy on plagiarism?",
  "session_id": "uuid-1234",
  "tier_level": 2,
  "department": "Physics"
}
```
- **Response (Streaming Event Stream)**:
  - Event payload yields tokens.
  - Final event contains citation details:
```json
{
  "event": "citations",
  "data": [
    {
      "filename": "academic_handbook.pdf",
      "page": 12,
      "section": "Academic Integrity Code"
    }
  ]
}
```
"""

# 20. TESTING.md
DOCS_DATA["TESTING.md"] = """# Testing Architecture

## 1. Unit Testing
Unit tests target independent services and chunkers.
```bash
cd backend
python -m pytest tests/unit
```

## 2. Ingestion Workflow Integration Testing
Tests the structural-semantic chunker and Qdrant index creation workflows using local Temporal worker fixtures.
```bash
python -m pytest tests/integration
```

## 3. Grounding Verification & Hallucination Evaluations
Runs queries against a mock collection to ensure the Golden Rule returns exact responses when questions are ungrounded.
```bash
python -m pytest tests/evals
```

## 4. Load & Latency Scaling Tests
Uses Locust to test API query endpoint throughput under concurrent student loads.
```bash
locust -f tests/load/locustfile.py --headless -u 100 -r 10 --run-time 10m
```
Target: p95 latency < 5.0 seconds under 100 concurrent requests.
"""

# 21. DEPLOYMENT.md
DOCS_DATA["DEPLOYMENT.md"] = """# Production Deployment

## 1. AWS Infrastructure Topology

```
                   [AWS Route 53]
                         |
                [Application Load Balancer]
                         |
           +-------------+-------------+
           |                           |
           v                           v
  [ECS Fargate API]            [ECS Ingestion worker]
  (Auto-scaling)               (Temporal task worker)
           |                           |
     +-----+-----+               +-----+-----+
     v           v               v           v
[PostgreSQL]  [Redis]     [Qdrant Cluster] [vLLM on Modal]
```

## 2. Ingestion Scaling Config
- Ingestion tasks run on separate ECS Fargate instances configured with 4 vCPUs and 16GB RAM to handle heavy PDF parsing via Marker.

## 3. Database Migration Procedures
1. Run Alembic migrations prior to deploying ECS API tasks.
2. If migrations fail, the deployment is rolled back automatically (Blue/Green Deployment).
"""

# 22. CHANGELOG.md
DOCS_DATA["CHANGELOG.md"] = """# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]
- Proposed updates for URL / HTML scraper ingestion workflows.

## [0.1.0] - 2026-06-30
### Added
- Core FastAPI API structures.
- PostgreSQL schema definitions and Alembic files.
- Document chunking using structural-semantic logic.
- Redis-based caching hooks.
- Citation tracking schemas.
"""

# 23. ONBOARDING.md
DOCS_DATA["ONBOARDING.md"] = """# Engineering Onboarding Guide

Welcome to the SLM engineering team! Follow this guide to ramp up.

## 1. Required Reading List
Please review the system specifications in this order before modifying files:
1. [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md): Core vision and rules.
2. [PRD.md](PRD.md): Product scope.
3. [TECH_SPEC.md](TECH_SPEC.md): System architecture.
4. [ENV.md](ENV.md): Environment configs.
5. [SETUP.md](SETUP.md): Run the app locally.

## 2. First-Issue Contribution Guide
- Search the issue tracker for `good-first-issue` tags.
- Verify that your updates run without breaking lint rules:
  `black . && ruff check .`
- Add unit tests for any new chunker routines in `backend/tests/unit`.
"""

# 24. DX.md
DOCS_DATA["DX.md"] = """# Developer Experience (DX)

## 1. Hot-Reload Configurations
- **Backend API**: Runs locally using uvicorn with reload enabled:
  `uvicorn backend.main:app --reload --port 8000`
- **Frontend SPA**: Runs using Vite hot-reloading:
  `npm run dev`

## 2. Development Automation (Makefile)
The repository contains a `Makefile` in the root folder with standard shortcuts:

```make
dev:
	docker compose up -d postgres redis qdrant temporal
	cd backend && uvicorn backend.main:app --reload

test:
	cd backend && python -m pytest tests/

lint:
	black .
	ruff check . --fix
```
"""

# 25. GLOSSARY.md
DOCS_DATA["GLOSSARY.md"] = """# Technical Glossary

- **RAG (Retrieval-Augmented Generation)**: The method of fetching external document contexts to ground LLM query responses.
- **BM25**: A classic term-frequency keyword matching algorithm used for sparse document retrieval.
- **Reciprocal Rank Fusion (RRF)**: A search merging strategy that combines rank scores from dense and sparse search passes.
- **Cross-Encoder Reranker**: A transformer model that scores prompt-context pairs directly to reorder matches.
- **Grounding**: The process of validating that generated text contains only facts that directly correspond to source materials.
- **Entailment**: The semantic relationship where a generated sentence is logically supported by a context chunk.
"""

# 26. FAQ.md
DOCS_DATA["FAQ.md"] = """# Frequently Asked Questions (FAQ)

### Why isn't SLM a chatbot?
SLM is an academic reference engine. Unlike conversational chatbots, SLM does not have open-ended conversations. If information cannot be found in the knowledge base, it returns `"Information not found in the university knowledge base."` to prevent hallucinations.

### What happens if a document isn't indexed yet?
The document is uploaded, and the ingestion status is set to `queued` or `parsing`. Until the Temporal workflow completes and vectors are upserted to Qdrant, queries will not locate facts from this document.

### Why does it say "Information not found..."?
This means that neither dense vector search nor sparse BM25 search located chunks with relevance scores above the `0.35` threshold.

### How are citations verified?
The system maps generated sentences back to retrieved chunks and verifies matching page numbers and filenames.
"""

# 27. LOCAL_LLM_SETUP.md
DOCS_DATA["LOCAL_LLM_SETUP.md"] = """# Local LLM Serving

For local development without accessing Modal/Baseten cloud GPU hosting:

## 1. Setup Local LLM Exporter (llama.cpp or Ollama)
Deploy a local Ollama server running Llama-3.1-8B-Instruct or Qwen2.5-7B-Instruct.

```bash
ollama run qwen2.5:7b-instruct
```

## 2. Configure Backend Integration
In your local `.env` file, point vLLM configurations to the local server endpoint:

```ini
VLLM_API_URL=http://localhost:11434/v1
```

## 3. Known Limitations
- Reranking cross-encoders might run slowly on CPUs.
- Entailment classification checks will have increased latency compared to cloud GPUs.
"""

# 28. ARCHAEOLOGY.md
DOCS_DATA["ARCHAEOLOGY.md"] = """# System Design Archaeology

This document records the rationale behind specific architectural choices:

### 2026-06-15: Removal of LangChain Framework
We removed LangChain abstractions from the query and indexing pipelines. LangChain's internal thread handling introduced 300ms+ overhead and made tracking request errors difficult. We migrated to native LiteLLM and Qdrant SDK implementations instead.

### 2026-06-20: Concurrent Entailment Checks
Originally, we evaluated answer hallucinations in a sequential second-pass LLM call. This added 2.0s of latency. We redesigned the engine to parse sentences from the stream and execute entailment checks concurrently, keeping latency under the 5.0-second limit.
"""

# 29. PERFORMANCE.md
DOCS_DATA["PERFORMANCE.md"] = """# Latency Budgets & Performance Metrics

To achieve our target end-to-end response latency of **under 5.0 seconds** (p95), the pipeline allocates the following millisecond budgets:

| Stage | Budget (p95) | Cumulative | Lever if Regressed |
|---|---|---|---|
| **Intent Classify** | 200ms | 200ms | Fallback to simple regex router |
| **Qdrant Search** | 100ms | 300ms | Optimize database indexing |
| **Reranking** | 400ms | 700ms | Scale cross-encoder GPU size |
| **vLLM First Token** | 800ms | 1500ms | Increase continuous batching limits |
| **vLLM Stream (p95)**| 2000ms | 3500ms | Limit max tokens generated |
| **Entailment Check** | 800ms (concurrent) | 3500ms | Run on separate GPU worker |
| **Total Target** | **< 5.0s** | **3500-4500ms** | Check pipeline bottlenecks |
"""

# 30. OBSERVABILITY.md
DOCS_DATA["OBSERVABILITY.md"] = """# Observability & Alerts

## 1. Prometheus Metrics Exporter
The backend exposes the following metrics:
- `gpu_queue_depth`: Tracks queued generation requests on vLLM.
- `reranker_latency_ms`: Duration of reranking passes.
- `qdrant_query_latency_ms`: Duration of vector searches.
- `entailment_failure_rate`: Rate of failed sentence checks (indicating possible hallucinations).

## 2. Grafana Dashboards
The SRE dashboard tracks:
- Average query latencies.
- Cache hit ratios.
- Vector database size.

## 3. Alerts Thresholds
- **Warning**: `gpu_queue_depth > 15` for 1 minute.
- **Critical**: `reranker_latency_ms > 1000ms` for 2 consecutive minutes.
"""

# 31. INCIDENT_RUNBOOK.md
DOCS_DATA["INCIDENT_RUNBOOK.md"] = """# Incident Response Runbook

This document outlines mitigation steps for operational failures.

## 1. GPU Queue Saturation
- **Symptom**: `gpu_queue_depth` alert triggers. Latencies exceed 8.0s.
- **Diagnosis**: Run `docker compose logs vllm` to check batch capacity constraints.
- **Mitigation**: Scale the ECS task count or increase vLLM worker nodes on Modal.

## 2. High Grounding Failure Rate
- **Symptom**: Spike in queries returning the `"Information not found in the university knowledge base."` string.
- **Diagnosis**: Check if Qdrant collection is accessible or if file paths failed to load.
- **Mitigation**: Restart Qdrant nodes and verify document checksum records in Postgres.
"""

# 32. SECURITY.md
DOCS_DATA["SECURITY.md"] = """# Security Policy

## 1. Authentication
All API endpoints (except login) require a signed JWT token passed in the header:
`Authorization: Bearer <access_token>`

## 2. File Path Traversal Protections
Ensure all file retrievals validate that requested paths remain strictly within the target department directory.
```python
def get_secure_path(base_dir: str, file_path: str) -> str:
    resolved = os.path.abspath(os.path.join(base_dir, file_path))
    if not resolved.startswith(os.path.abspath(base_dir)):
        raise PermissionError("Access Denied: Path Traversal Attempt")
    return resolved
```

## 3. Tier-based access control
Qdrant vectors are query-filtered using payload checks:
`filter={"must": [{"key": "tier_level", "match": {"value": user_tier}}]}`
"""

# 33. BUGS.md
DOCS_DATA["BUGS.md"] = """# Known Issues & Bug Log

This document tracks system bugs and active resolutions.

## Bug Registry Template
```markdown
### [BUG-00X] Title
- **Symptom**: Description of issue.
- **Repro Steps**: Commands to reproduce.
- **Severity**: (Low/Medium/High).
- **Owner**: Assigned developer.
- **Status**: (Open/Investigating/Resolved).
```

---

*No active bugs recorded.*
"""

# 34. AUDIT.md
DOCS_DATA["AUDIT.md"] = """# Compliance & Search Auditing

To maintain trust and evaluate RAG answer alignments:

## 1. Logged Parameters
Every generation query logs the following records to PostgreSQL:
- User ID.
- Source documents retrieved.
- Re-ranking scores.
- Grounding evaluation results.

## 2. Log Retention
Audit logs are stored in PostgreSQL for **180 days** before being archived.

## 3. Review Access
Department heads can audit queries to investigate dispute reports.
"""

# 35. CONTRIBUTING.md
DOCS_DATA["CONTRIBUTING.md"] = """# Contributing Guidelines

Thank you for contributing to SLM!

## 1. Pull Request Flow
1. Branch from `main` using descriptive names (`feature/xxx`).
2. Implement your changes and verify coverage.
3. Run prompt regression tests:
   `python scripts/evaluate_prompts.py`
4. Submit PR and request review from module owners.

## 2. Required Checks
All PRs must pass:
- `black` and `ruff` lint checks.
- Zero type errors on `mypy` evaluations.
- Passing unit test suite.
"""

# 36. ROADMAP.md
DOCS_DATA["ROADMAP.md"] = """# Project Roadmap

## Phase 1: Core MVP (Current)
- [x] Ingestion of PDF, DOCX, and TXT files.
- [x] Hybrid search and BGE re-ranking.
- [x] vLLM-grounded answers.
- [x] Inline citation mapping.

## Phase 2: Web Ingestion
- [ ] Ingestion of institutional URLs.
- [ ] Automated change-detection on course page HTMLs.

## Phase 3: Multimedia Ingestion
- [ ] Lecture video transcription ingestion.
- [ ] Audio note search and timestamp mapping.
"""

# 37. PRICING.md
DOCS_DATA["PRICING.md"] = """# Operational Cost Model (Draft)

This document provides a cost breakdown for hosting the SLM infrastructure.

## 1. Inference Costs (vLLM on Modal)
- **Model**: Qwen2.5-14B-Instruct.
- **Host**: A100 GPU instance ($2.20/hour active runtime).
- **Average Cost per Query**: ~$0.005 (assuming active batching).

## 2. Storage Costs
- **Qdrant Vector DB**: ~$100/month for cluster hosting.
- **PostgreSQL Database**: ~$50/month.
- **AWS S3 Storage**: ~$10/month.

## 3. Pricing Matrix
Estimated license cost model per university seat: **$2.00/student/year** to cover computing overheads.
"""

# 38. TERMS_OF_USE.md
DOCS_DATA["TERMS_OF_USE.md"] = """# Institutional Terms of Use (Draft)

Welcome to the ITM Student Learning Machine (SLM).

## 1. Acceptable Use
SLM is provided to assist students with course navigation and policy reference. It is not an automated writer; using outputs directly to submit assignments without citation may violate academic integrity policies.

## 2. Accuracy Disclaimer
While the system implements strict anti-hallucination layers, users must verify answers against the cited page numbers of official documentation.

## 3. Administration
Institutional administrators reserve the right to review audit logs to ensure compliance with university guidelines.
"""

# 39. DATA_PRIVACY.md
DOCS_DATA["DATA_PRIVACY.md"] = """# Data Privacy & Retention Policy

## 1. Collection Limits
SLM collects:
- User email and department settings.
- Submitted queries.
- Generation latencies and search evaluations.

## 2. GDPR & FERPA Compliance
- Student queries are never shared with external LLM providers (processed entirely on local/private vLLM endpoints).
- Students can request full data deletion at any time.

## 3. Training Exclusions
User queries and custom notes are **never** used to train models without explicit opt-in agreements.
"""

# 40. CHAOS_ENGINEERING.md
DOCS_DATA["CHAOS_ENGINEERING.md"] = """# Chaos Engineering Scenarios

This document outlines planned system resilience evaluations.

## 1. Redis Down Scenario
- **Failure**: Kill Redis container during active querying.
- **Expected Behavior**: Cache layer is skipped; queries fallback directly to Qdrant searches. 
- **Recovery**: Docker restarts the Redis container; normal operations resume.

## 2. vLLM Container Loss
- **Failure**: Disconnect Modal GPU nodes.
- **Expected Behavior**: API returns a 503 service error. The system must **never** return ungrounded responses.
"""

# 41. DATA_POISONING.md
DOCS_DATA["DATA_POISONING.md"] = """# Document Integrity & Ingestion Threat Model

To protect the knowledge base from data poisoning and malicious document uploads:

## 1. Ingestion Integrity Rules
- **Checksum Verification**: Every document must compute a SHA-256 hash. Duplicate checksum uploads are rejected.
- **Tier-1 Approval Gates**: Uploads to Tier 1 (Official Policies) require admin digital signature validation.

## 2. Quarantine Procedures
Documents with formatting mismatches or parse failures are isolated in `AWS S3 /quarantine/` directories.
"""

# 42. MULTI_TENANCY.md
DOCS_DATA["MULTI_TENANCY.md"] = """# Multi-Tenancy Architecture

SLM isolates departments and campuses using Qdrant payload filters.

## 1. Logical Isolation
All search requests construct logical query filters:

```json
{
  "filter": {
    "must": [
      { "key": "department", "match": { "value": "Physics" } },
      { "key": "tier_level", "match": { "value": 2 } }
    ]
  }
}
```

This enforces strict compartmentalization without requiring separate Qdrant collection deployments.

## 2. Infrastructure Isolation
Tier 1 official institutional documents are shared globally across the university cluster, while Tier 2/3 materials remain restricted by department scopes.
"""

# 43. GOVERNANCE.md
DOCS_DATA["GOVERNANCE.md"] = """# Content Governance Workflows

SLM enforces access control gates on document uploads:

```
[Document Upload Request]
           |
           v
   [Identify Tier]
           |
           +-----------------------+-----------------------+
           | Tier 1                | Tier 2                | Tier 3
           v                       v                       v
 [Admin Verification Sign-off] [Faculty Uploader Check] [No signature needed]
           |                       |                       |
           +-----------------------+-----------------------+
                                   |
                                   v
                      [Temporal Ingestion Trigger]
```

All modifications are audited in the relational history tables.
"""

# 44. COMPLIANCE.md
DOCS_DATA["COMPLIANCE.md"] = """# Regulatory Compliance

## 1. FERPA Compliance
SLM does not store or process student grades, financial details, or official transcripts, conforming to FERPA requirements.

## 2. Accessibility (WCAG 2.1)
The Next.js 14 frontend components strictly utilize accessible Radix primitives, supporting keyboard navigation (Tab + Enter) and screen readers.

## 3. Academic Integrity
The user interface displays citations prominently, reminding students to cite reference sources in their work.
"""

# 45. MARKETPLACE.md
DOCS_DATA["MARKETPLACE.md"] = """# Publisher Marketplace Integrations

> [!NOTE]
> **MVP Limitation**: The Publisher Marketplace is a conceptual feature and is explicitly excluded from the current MVP scope.

## 1. Vision
Future expansions will support a marketplace for purchasing licensed textbook modules as Tier 3 reference materials.

## 2. Content Packs
Approved publishers will upload encrypted PDFs directly to a secure bucket, indexing them with department-level subscription keys.
"""

# Write all files to the repository root directory
def write_all_docs():
    os.makedirs("d:\\SLM", exist_ok=True)
    
    summary_table = []
    
    for filename, content in DOCS_DATA.items():
        file_path = os.path.join("d:\\SLM", filename)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content.strip() + "\n")
        
        # Calculate a brief one-line purpose for the summary table
        first_line = content.strip().split("\n")[0].replace("#", "").strip()
        summary_table.append((filename, first_line))
        
    print("Files successfully generated:")
    print("| Filename | Purpose | Status |")
    print("|---|---|---|")
    for fname, purpose in summary_table:
        status = "generated"
        if fname in ["TERMS_OF_USE.md", "PRICING.md"]:
            status = "needs-legal-review"
        elif fname in ["ENV.md", "DEPLOYMENT.md"]:
            status = "needs-infra-values-filled-in"
        print(f"| [{fname}](file:///d:/SLM/{fname}) | {purpose} | {status} |")

if __name__ == "__main__":
    write_all_docs()

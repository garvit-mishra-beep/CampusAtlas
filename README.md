# Student Learning Machine (SLM)

A retrieval-first academic intelligence platform for university students.

> [!IMPORTANT]
> **THE GOLDEN RULE (Safety Critical):**
> If evidence does not exist in the indexed knowledge base, the system MUST return exactly:
> `"Information not found in the university knowledge base."`
> No paraphrasing, fallback on model memory, or speculation is allowed.

---

## 🧭 Documentation Index & Map

All project design files are structured under the `docs/` directory.

- **[System Directory Map (docs/MAP.md)](docs/MAP.md)**: Absolute list of all 45 design specifications.
- **[Readiness Audit Report (docs/documentation_readiness_audit.md)](docs/documentation_readiness_audit.md)**: Forensic audit status.
- **[Evaluation Specification (docs/03-engineering/EVALUATION.md)](docs/03-engineering/EVALUATION.md)**: RAG pipeline metrics.

### Onboarding Reading Paths
- **New Developer**: [ONBOARDING.md](docs/09-reference/ONBOARDING.md) → [PROJECT_CONTEXT.md](docs/01-product/PROJECT_CONTEXT.md) → [SETUP.md](docs/04-operations/SETUP.md)
- **Backend Engineer**: [TECH_SPEC.md](docs/02-architecture/TECH_SPEC.md) → [SCHEMA.md](docs/03-engineering/SCHEMA.md) → [API.md](docs/03-engineering/API.md)
- **Frontend Engineer**: [PRD.md](docs/01-product/PRD.md) → [API.md](docs/03-engineering/API.md) → [CONVENTIONS.md](docs/09-reference/CONVENTIONS.md)
- **Site Reliability Engineer (SRE)**: [DEPLOYMENT.md](docs/04-operations/DEPLOYMENT.md) → [OBSERVABILITY.md](docs/04-operations/OBSERVABILITY.md) → [INCIDENT_RUNBOOK.md](docs/04-operations/INCIDENT_RUNBOOK.md)

---

## 🛠️ Technology Stack

- **Frontend**: Next.js 15 App Router, React 19, TypeScript strict, Tailwind CSS v4, Radix UI primitives.
- **Backend**: FastAPI (async), Uvicorn.
- **Databases**: PostgreSQL 16 (metadata), Qdrant (hybrid dense+sparse vector index), Redis (session cache).
- **Orchestration**: Temporal.io workflows (document ingestion pipeline).
- **Serving Engine**: vLLM hosting Qwen2.5-14B-Instruct (Primary) and Llama-3.1-8B-Instruct (Entailment checks).

---

## 📁 Repository Directory Structure

```text
SLM/
├── backend/            # FastAPI async web server
│   ├── app/            # API endpoints and Temporal workers
│   └── tests/          # Pytest suite
├── frontend/           # Next.js 15 single page app
├── infrastructure/     # Local docker-compose configurations
├── docs/               # 10-tier structured documentation system
│   ├── MAP.md          # Complete documentation directory
│   ├── 00-overview/    # Changelog, FAQ, Glossary
│   ├── 01-product/     # PRD, Context, Phase-gated Roadmap
│   ├── 02-architecture/# Tech Spec, Decisions, Topology, Log
│   ├── 03-engineering/ # Schemas, Prompts, Models, APIs, Eval
│   └── 04-operations/ to 09-reference/
├── scratch/            # Development helper scripts
└── README.md           # This index & gateway
```

---

## 🚀 Local Development Setup

### 1. Prerequisite Environment Setup
Ensure Docker Desktop (with docker-compose), Node.js (>=18), and Python (>=3.12) are installed.

### 2. Stand Up Infrastructure services
```bash
cd infrastructure
docker compose up -d
```
This launches Postgres (5432), Redis (6379), Qdrant (6333), and Temporal server (7233/8080).

### 3. Backend Setup
Copy environment configurations:
```bash
cd ../backend
cp .env.example .env
```
Run locally:
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```
Backend health check: `GET http://localhost:8000/health`

### 4. Frontend Setup
```bash
cd ../frontend
npm install
npm run dev
```
Access the application at `http://localhost:3000`.

---

## 📡 Core API Endpoints

Full schemas are documented in [API.md](docs/03-engineering/API.md).

- **Upload Document**: `POST /documents/upload`
  Accepts files (PDF, DOCX, TXT), `department`, and `tier_level` metadata payloads.
- **Get Document Status**: `GET /documents/{document_id}`
  Returns processing, indexed, or failed statuses.
- **Query Stream**: `POST /query`
  Streams RAG answers containing citations and grounding references.

---

## 🧪 Testing and CI Gates

Execute test runner commands:
```bash
# Run backend pytest suite
cd backend
pytest -v

# Run frontend tests
cd ../frontend
npm test
```
All prompt edits and indexing pipeline updates must pass the evaluations detailed in [EVALUATION.md](docs/03-engineering/EVALUATION.md) before main branch deployment.
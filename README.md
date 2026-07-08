# 🎓 Student Learning Machine (SLM) / CampusAtlas

A retrieval-first academic intelligence platform for university students. SLM delivers reliable, citation-backed answers grounded directly in institutional course syllabi, guidelines, and university documents.

> [!IMPORTANT]
> **THE GOLDEN RULE (Safety Critical):**
> If evidence does not exist in the indexed knowledge base, the system MUST return exactly:
> `"Information not found in the university knowledge base."`
> No paraphrasing, fallback on model memory, or speculation is allowed.

---

## 🧭 Documentation Index & Map

All project design specifications are structured under the [docs/](file:///d:/SLM/docs) directory.

* 🗺️ **[System Directory Map (docs/MAP.md)](file:///d:/SLM/docs/MAP.md)**: Absolute list of all 45 design specifications.
* 🔍 **[Readiness Audit Report (docs/documentation_readiness_audit.md)](file:///d:/SLM/docs/documentation_readiness_audit.md)**: Forensic audit status.
* 🧪 **[Evaluation Specification (docs/03-engineering/EVALUATION.md)](file:///d:/SLM/docs/03-engineering/EVALUATION.md)**: RAG pipeline metrics.

### Onboarding Reading Paths
* 🆕 **New Developer**: [ONBOARDING.md](file:///d:/SLM/docs/09-reference/ONBOARDING.md) ➔ [PROJECT_CONTEXT.md](file:///d:/SLM/docs/01-product/PROJECT_CONTEXT.md) ➔ [SETUP.md](file:///d:/SLM/docs/04-operations/SETUP.md)
* ⚙️ **Backend Engineer**: [TECH_SPEC.md](file:///d:/SLM/docs/02-architecture/TECH_SPEC.md) ➔ [SCHEMA.md](file:///d:/SLM/docs/03-engineering/SCHEMA.md) ➔ [API.md](file:///d:/SLM/docs/03-engineering/API.md)
* 🎨 **Frontend Engineer**: [PRD.md](file:///d:/SLM/docs/01-product/PRD.md) ➔ [API.md](file:///d:/SLM/docs/03-engineering/API.md) ➔ [CONVENTIONS.md](file:///d:/SLM/docs/09-reference/CONVENTIONS.md)
* 🚀 **SRE / DevOps**: [DEPLOYMENT.md](file:///d:/SLM/docs/04-operations/DEPLOYMENT.md) ➔ [OBSERVABILITY.md](file:///d:/SLM/docs/04-operations/OBSERVABILITY.md) ➔ [INCIDENT_RUNBOOK.md](file:///d:/SLM/docs/04-operations/INCIDENT_RUNBOOK.md)

---

## 🛠️ Technology Stack

| Layer | Technology | Version / Details |
| :--- | :--- | :--- |
| **Frontend** | Next.js 15 App Router | React 19, TypeScript strict, Tailwind CSS, Radix UI primitives |
| **Backend** | FastAPI (async) | Python 3.12+, Uvicorn, SQLAlchemy |
| **Orchestration** | Temporal.io | Asynchronous document ingestion and parsing workflows |
| **Databases** | PostgreSQL 16 <br> Qdrant <br> Redis | Metadata storage <br> Hybrid dense+sparse vector search <br> Session & payload caching |
| **Serving & LLMs** | vLLM / LiteLLM | **Primary:** Qwen2.5-14B-Instruct <br>**Entailment Check:** Llama-3.1-8B-Instruct |

---

## 📁 Repository Directory Structure

```text
SLM/
├── backend/            # FastAPI async web server
│   ├── app/            # API endpoints, ingestion, retrieval, db models
│   ├── alembic/        # Relational schema migrations
│   └── tests/          # Pytest suite (generation, grounding, endpoint verification)
├── frontend/           # Next.js 15 single page app (React 19, Zustand)
├── infrastructure/     # Local docker-compose configurations (Postgres, Qdrant, Redis, Temporal)
├── docs/               # 10-tier structured documentation system
│   ├── MAP.md          # Complete documentation catalog
│   ├── 00-overview/    # Changelog, FAQ, Glossary
│   ├── 01-product/     # PRD, Context, Phase-gated Roadmap
│   ├── 02-architecture/# Tech Spec, Decisions (ADRs), Topology, Archaeology
│   ├── 03-engineering/ # Schemas, Prompts, Models, APIs, Evaluation
│   └── 04-operations/ to 09-reference/
├── scratch/            # Development helper scripts
├── tests/              # Additional verification and integration test suites
└── README.md           # This index & entrypoint
```

---

## 🚀 Local Development Setup

### 1. Prerequisites
Make sure you have the following installed:
* [Docker Desktop](https://www.docker.com/products/docker-desktop/) (with Compose v2.20+)
* [Node.js](https://nodejs.org/) (Version >= 18.0)
* [Python](https://www.python.org/) (Version >= 3.11)

### 2. Run Infrastructure Services
Launch all required datastores and services locally using Docker Compose:
```bash
cd infrastructure
docker compose up -d
```
This spins up:
* **PostgreSQL** at `localhost:5432`
* **Redis** at `localhost:6379`
* **Qdrant** at `localhost:6333` (Web UI at `http://localhost:6333/dashboard`)
* **Temporal Server** at `localhost:7233` (Web UI at `http://localhost:8080`)

### 3. Backend Setup
1. Copy the environment variables template:
   ```bash
   cd ../backend
   cp .env.example .env
   ```
2. Set up virtual environment and install packages:
   ```bash
   python -m venv .venv
   source .venv/bin/activate       # On Windows: .\.venv\Scripts\activate
   pip install -e ".[dev]"
   ```
3. Run database migrations:
   ```bash
   alembic upgrade head
   ```
4. Start the FastAPI development server:
   ```bash
   uvicorn app.main:app --reload
   ```
   Verify health: `curl http://localhost:8000/health` (returns `{"status": "ok"}`)

### 4. Frontend Setup
1. Install dependencies:
   ```bash
   cd ../frontend
   npm install
   ```
2. Start the dev client:
   ```bash
   npm run dev
   ```
   Open `http://localhost:3000` to interact with the Next.js client.

---

## 📡 Core API Endpoints

Full API schema descriptions are available in [docs/03-engineering/API.md](file:///d:/SLM/docs/03-engineering/API.md).

* **Upload Document**: `POST /documents/upload`
  * Accepts files (`PDF`, `DOCX`, `TXT`), along with `department` and `tier_level` metadata.
* **Get Document Status**: `GET /documents/{document_id}`
  * Query status (`processing`, `indexed`, `failed`) of document ingestion.
* **Query RAG**: `POST /query`
  * Streamed RAG responses with inline citations and sources.

---

## 🧪 Testing & CI Gates

Ensure all tests pass before proposing any pull requests or modifications.

```bash
# Run backend pytest suite
cd backend
pytest -v

# Run frontend tests
cd ../frontend
npm test
```

> [!NOTE]
> All prompt updates or retrieval pipeline modifications must pass the evaluation benchmark suite described in [EVALUATION.md](file:///d:/SLM/docs/03-engineering/EVALUATION.md) before merging to `main`.
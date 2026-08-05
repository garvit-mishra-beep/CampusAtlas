# CampusAtlas — Backend

FastAPI service for **Administrative Intelligence (V1)**. This is the **Phase 1
foundation**: configuration, structured logging, database/Redis infrastructure,
error handling, and operational endpoints. No AI, retrieval, ingestion, or
governance logic exists yet — see `../docs/` for the design and later phases.

## Requirements

- Python 3.12+
- PostgreSQL 16 + pgvector (via Docker Compose)
- Redis 7

## Setup

```bash
python -m venv .venv
source .venv/Scripts/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp ../.env.example ../.env            # or export the vars another way
```

## Run

```bash
uvicorn app.main:app --reload --port 8000
```

Operational endpoints:

| Endpoint    | Purpose                                          |
|-------------|--------------------------------------------------|
| `GET /health`  | Liveness (no dependency checks)               |
| `GET /ready`   | Readiness (DB + Redis reachable; 503 if not)  |
| `GET /version` | App name, version, environment                |
| `GET /docs`    | Swagger UI                                     |

The versioned product API is reserved at `/api/v1` (empty until later phases).

## Ingestion worker (Phase 3B)

Document parsing/normalization runs in a separate ARQ worker, not the API
process. It needs the heavy Docling parsing stack (the `parsing` extra):

```bash
pip install -e ".[parsing]"          # installs Docling (large — pulls an ML stack)
arq app.workers.settings.WorkerSettings
```

The API image must NOT install `[parsing]` — only the worker parses. In Docker,
the `worker` service builds with `PIP_INSTALL_TARGET=.[parsing]`. Tests run
without the full stack: the parser-adapter mapping is unit-tested against the
lightweight `docling-core` types (in the `dev` extra); the end-to-end real-parse
test is skipped unless Docling is installed.

## Database migrations (Alembic)

```bash
alembic upgrade head        # applies the pgvector-extension migration
alembic revision -m "..."   # (later phases) create a new migration
```

The DB URL is read from `DATABASE_URL` in the environment, never from
`alembic.ini`.

## Quality gates

```bash
ruff check .
black --check .
mypy app
pytest
```

# CampusAtlas V1 — Environment Configuration Guide

## Overview

CampusAtlas V1 uses a layered environment variable system:

1. **Docker Compose `.env`** — Infrastructure credentials (PostgreSQL, Redis, Temporal passwords)
2. **`env/backend.env`** — Backend application configuration (database URLs, secrets, LLM settings)
3. **`frontend/.env.local`** — Frontend configuration (API URL)
4. **Shell environment** — Docker runtime injects these into containers

## Environment Separation

| Environment | Compose File | Env File | Purpose |
|-------------|-------------|----------|---------|
| Development | `infrastructure/docker-compose.yml` | `backend/.env` | Local dev with hot-reload |
| Testing | `infrastructure/docker-compose.prod.yml` | `env/backend.env` | CI/CD test runs |
| Production | `infrastructure/docker-compose.prod.yml` | `env/backend.env` | Production deployment |

## File Locations

```
infrastructure/
├── env/
│   ├── backend.env.template      # Template (safe to commit)
│   └── backend.env               # Actual values (DO NOT COMMIT)
├── .env                          # Compose variables (DO NOT COMMIT)
├── .env.template                 # Template (safe to commit)
├── docker-compose.prod.yml       # Production stack
└── docker-compose.yml            # Development infrastructure only

backend/
├── .env                          # Development environment (DO NOT COMMIT)
├── .env.example                  # Development template (safe to commit)

frontend/
├── .env.local                    # Frontend environment (DO NOT COMMIT)
└── .env.example                  # Frontend template (safe to commit)
```

## Environment Variable Reference

### Infrastructure (Compose `.env`)

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `POSTGRES_PASSWORD` | **Yes** | — | PostgreSQL superuser password |
| `POSTGRES_USER` | No | `campusatlas` | PostgreSQL username |
| `POSTGRES_DB` | No | `campusatlas` | PostgreSQL database name |
| `REDIS_PASSWORD` | No | — | Redis password (empty = no auth) |
| `TEMPORAL_PG_USER` | No | `campusatlas` | Temporal's PostgreSQL user |
| `TEMPORAL_PG_PASSWORD` | **Yes** | — | Temporal's PostgreSQL password |

### Backend (`env/backend.env`)

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| **Database** | | | |
| `DATABASE_URL` | **Yes** | — | PostgreSQL async connection string |
| **Cache** | | | |
| `REDIS_URL` | **Yes** | — | Redis connection string (with password if set) |
| **Vector DB** | | | |
| `QDRANT_URL` | **Yes** | `http://qdrant:6333` | Qdrant HTTP endpoint |
| `QDRANT_API_KEY` | No | — | Qdrant API key for auth-enabled clusters |
| **Workflow Engine** | | | |
| `TEMPORAL_HOST` | **Yes** | `temporal:7233` | Temporal server address |
| `TEMPORAL_TASK_QUEUE` | No | `ingestion-tasks` | Temporal task queue name |
| **Security** | | | |
| `JWT_SECRET` | **Yes** | — | HMAC-SHA256 signing key (min 32 chars) |
| `JWT_ALGORITHM` | No | `HS256` | JWT signing algorithm |
| `JWT_EXPIRY_MINUTES` | No | `60` | Token lifespan in minutes |
| **Admin Bootstrap** | | | |
| `ADMIN_USERNAME` | No | `admin` | Initial admin username |
| `ADMIN_PASSWORD_HASH` | No | — | Bcrypt hash of admin password |
| **CORS** | | | |
| `CORS_ORIGINS` | **Yes** | — | Comma-separated allowed origins |
| **LLM / Generation** | | | |
| `GENERATION_MODEL` | No | `ollama/gemma3:4b` | LLM model (LiteLLM format) |
| `GENERATION_API_BASE` | No | — | LLM API base URL |
| `GENERATION_API_KEY` | No | — | LLM API key |
| `GENERATION_TEMPERATURE` | No | `0.1` | LLM sampling temperature |
| `GENERATION_MAX_TOKENS` | No | `1000` | Max tokens per response |
| **Grounding** | | | |
| `GROUNDING_THRESHOLD` | No | `0.7` | Similarity threshold (0-1) |
| **File Upload** | | | |
| `MAX_UPLOAD_SIZE` | No | `52428800` | Max upload size in bytes (50 MB) |
| `ALLOWED_EXTENSIONS` | No | `pdf,docx,txt` | Comma-separated allowed extensions |

### Frontend (`frontend/.env.local`)

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `NEXT_PUBLIC_API_URL` | **Yes** | `http://localhost:8000` | Backend API URL (public) |

## Secrets Management

### Rules

1. **Never commit secrets to the repository.** The `.gitignore` excludes `.env` files.
2. **Use strong, unique passwords.** Generate with:
   ```bash
   # Linux/Mac
   openssl rand -hex 32
   
   # Windows (PowerShell)
   [System.Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
   ```
3. **Rotate secrets periodically.** Update `JWT_SECRET` and database passwords on a schedule.
4. **Use environment-specific secrets.** Development, staging, and production must have different values.

### Generating Required Secrets

```bash
# JWT Secret (64 hex chars)
openssl rand -hex 32

# PostgreSQL Password
openssl rand -base64 24

# Redis Password
openssl rand -base64 24

# Admin Password Hash
python backend/tools/create_admin.py
```

### For Production Deployments

For production, consider using:
- **Docker Secrets** (Swarm mode) for file-based secrets
- **Hashicorp Vault** or **AWS Secrets Manager** for dynamic secrets
- **SOPS** (Mozilla) for encrypted secrets in Git

## Environment Validation on Startup

The backend validates required environment variables on startup via Pydantic's `BaseSettings`. If a required variable is missing or invalid, the application will fail to start with a clear error message.

```python
# Example: Missing DATABASE_URL
pydantic.errors.PydanticUserError: Field "DATABASE_URL" is required
```

The backend also validates:
- `JWT_SECRET` minimum length (32 characters)
- `GROUNDING_THRESHOLD` range (0.0 to 1.0)
- `MAX_UPLOAD_SIZE` must be positive
- `GENERATION_TEMPERATURE` range (0.0 to 2.0)

## Common Configurations

### Development (Local Machine)

```bash
# backend/.env
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/slm
REDIS_URL=redis://localhost:6379/0
QDRANT_URL=http://localhost:6333
TEMPORAL_HOST=localhost:7233
JWT_SECRET=dev-secret-key-not-for-production-12345678
GENERATION_MODEL=ollama/gemma3:4b
CORS_ORIGINS=http://localhost:3000
```

### Production (Docker)

```bash
# infrastructure/env/backend.env
DATABASE_URL=postgresql://campusatlas:PASSWORD@postgres:5432/campusatlas
REDIS_URL=redis://:PASSWORD@redis:6379/0
QDRANT_URL=http://qdrant:6333
TEMPORAL_HOST=temporal:7233
JWT_SECRET=<64-hex-char-string>
ADMIN_PASSWORD_HASH=<bcrypt-hash>
CORS_ORIGINS=https://your-domain.com
GENERATION_MODEL=ollama/gemma3:4b
GENERATION_API_BASE=http://ollama:11434
```

### Ollama LLM Provider

If using Ollama, ensure:
1. Ollama is running and accessible from the Docker network
2. The model specified in `GENERATION_MODEL` is pulled (`ollama pull gemma3:4b`)
3. `GENERATION_API_BASE` points to the Ollama host (e.g., `http://ollama:11434`)
4. Add an Ollama service to the compose file if running in Docker:

```yaml
ollama:
  image: ollama/ollama:latest
  container_name: campusatlas-ollama
  restart: unless-stopped
  volumes:
    - ollama-data:/root/.ollama
  expose:
    - "11434"
  networks:
    - backend
```

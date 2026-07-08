# SPRINT0_SERVICE_HEALTH.md

## Service Health Check

Based on examination of `infrastructure/docker-compose.yml` and Docker CLI output.

| Service | Status | Port | Health Endpoint | Response | Startup Command | Failure Cause | Recovery Procedure |
|---------|--------|------|-----------------|----------|-----------------|---------------|--------------------|
| PostgreSQL | NOT_RUNNING (Docker daemon unreachable) | 5432/tcp | `pg_isready -U postgres` (internal) | N/A | `docker compose up -d postgres` | Docker Desktop not running or daemon inaccessible | Start Docker Desktop, then run `docker compose up -d` |
| Redis | NOT_RUNNING (Docker daemon unreachable) | 6379/tcp | `redis-cli ping` (internal) | N/A | `docker compose up -d redis` | Docker Desktop not running or daemon inaccessible | Start Docker Desktop, then run `docker compose up -d redis` |
| Qdrant | NOT_RUNNING (Docker daemon unreachable) | 6333/tcp | `http://localhost:6333/health` (internal) | N/A | `docker compose up -d qdrant` | Docker Desktop not running or daemon inaccessible | Start Docker Desktop, then run `docker compose up -d qdrant` |
| Temporal | NOT_RUNNING (Docker daemon unreachable) | 7233/tcp (gRPC) | `grpc_health_probe -addr=:7233` (internal) | N/A | `docker compose up -d temporal` | Docker Desktop not running or daemon inaccessible | Start Docker Desktop, then run `docker compose up -d temporal` |
| Temporal UI | NOT_RUNNING (Docker daemon unreachable) | 8080/tcp | N/A (UI) | N/A | `docker compose up -d temporal-ui` | Docker Desktop not running or daemon inaccessible | Start Docker Desktop, then run `docker compose up -d temporal-ui` |
| Backend API (FastAPI) | NOT_RUNNING (no container defined in compose; likely runs outside compose) | 8000/tcp (typical) | `/docs` or `/health` if defined | N/A | `uvicorn app.main:app --host 0.0.0.0 --port 8000` (see Dockerfile or README) | Application not started | Start the backend service per project documentation |

### Notes
- The `docker ps` command failed with: `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; check if the path is correct and if the daemon is running: open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.` indicating Docker Desktop is not running or the named pipe is unavailable.
- No containers for the above services were found; therefore, all services are considered not running.
- Due to environment restrictions, direct port probing (e.g., `curl`, `nc`) could not be performed to verify service availability.
- The backend API is not defined in `docker-compose.yml`; it is likely intended to run outside of Docker (e.g., via `uvicorn`). No running process matching `uvicorn` or `python` with the backend was observed in process list.

### Recovery Procedure Summary
1. Ensure Docker Desktop is running and accessible.
2. Navigate to the project root and execute `docker compose up -d` to start all defined services.
3. Start the backend API using the appropriate command (consult `README.md` or Dockerfile).
4. Verify service health via the respective health endpoints once containers are up.
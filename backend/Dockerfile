# syntax=docker/dockerfile:1
# ---------------------------------------------------------------------------
# CampusAtlas backend — multi-stage production image.
# Stage 1 builds an isolated virtualenv; stage 2 is a slim runtime that copies
# only the venv + application code, runs as a non-root user, and self-heals via
# a healthcheck against /health.
# ---------------------------------------------------------------------------

FROM python:3.12-slim AS builder

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Build into a dedicated venv so it can be copied wholesale into the runtime.
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install target: "." for the API image, ".[parsing]" for the worker image
# (the worker needs Docling's heavy parsing stack; the API must not carry it).
ARG PIP_INSTALL_TARGET="."

# Install dependencies first (better layer caching), then the app itself.
COPY pyproject.toml README.md ./
COPY app ./app
RUN pip install --upgrade pip && pip install "${PIP_INSTALL_TARGET}"

# ---------------------------------------------------------------------------

FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH"

# Non-root runtime user.
RUN groupadd --system app && useradd --system --gid app --home /app app

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./alembic.ini
COPY pyproject.toml README.md ./

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status==200 else 1)"

# Apply migrations (enables pgvector; idempotent) then serve.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]

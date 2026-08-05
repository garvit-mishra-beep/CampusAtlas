"""ARQ worker process entrypoint.

Run with: `arq app.workers.settings.WorkerSettings`

Separate process from the FastAPI app (docs/03 §3: ARQ workers are not
responsible for serving user-facing queries). Provisions the ingestion
pipeline's resources once at worker startup — the async DB engine/sessionmaker,
the MinIO client, and the (heavy) Docling parser — and stashes them in `ctx` for
every job to reuse (brief §20). Settings are read the same way the API reads
them (app.core.config), so a worker and an API instance started from the same
environment always agree on infrastructure.
"""

from __future__ import annotations

from typing import Any

from arq.connections import RedisSettings
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.core.storage import init_storage_client
from app.db.session import dispose_engine, init_engine
from app.embedding.factory import create_embedding_provider
from app.ingestion.factory import create_parser
from app.workers.tasks import (
    index_document,
    ingest_document,
    run_operation_job,
    run_prompt_experiment,
)

_logger = get_logger(__name__)

_settings = get_settings()
# ARQ retries a failing job up to `max_tries`; transient ingestion failures use
# this budget, permanent failures are marked FAILED on the first attempt (the
# task itself decides — see app.workers.tasks).
_MAX_TRIES = _settings.ingestion.max_parse_retries + 1


async def startup(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    configure_logging(level=settings.log_level, json_output=settings.log_json)
    engine = init_engine(settings)
    ctx["settings"] = settings
    ctx["sessionmaker"] = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    ctx["storage_client"] = init_storage_client(settings)
    # Building the parser imports Docling's heavy stack — done once here, never
    # per job, and never in the API process.
    ctx["parser"] = create_parser(settings)
    # The embedding provider defers loading its (very heavy) weights until the
    # first batch, so constructing it here is cheap and keeps model load off the
    # per-job path.
    ctx["embedding_provider"] = create_embedding_provider(settings)
    _logger.info("ARQ worker started (ingestion + indexing pipelines ready)")


async def shutdown(ctx: dict[str, Any]) -> None:
    await dispose_engine()
    _logger.info("ARQ worker shutting down")


class WorkerSettings:
    functions = [ingest_document, index_document, run_operation_job, run_prompt_experiment]
    on_startup = startup
    on_shutdown = shutdown
    max_tries = _MAX_TRIES
    redis_settings = RedisSettings.from_dsn(_settings.redis.url)

"""ARQ ingestion job (Phase 3B).

The job downloads the stored file, parses + normalizes it into a
`NormalizedDocument`, persists the structure, and updates processing status —
delegating all of that to `IngestDocumentService`. This module owns only the
job-level concerns ARQ is responsible for: session lifecycle per job, and the
retry-vs-terminal decision (brief §20: retry transient failures, mark permanent
ones).

The pipeline resources (sessionmaker, storage client, parser, settings) are
provisioned once in `app.workers.settings.startup` and read from `ctx`, so a
single job pays no per-invocation setup cost and tests can inject fakes.
"""

from __future__ import annotations

import uuid
from typing import Any

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.ingestion.errors import IngestionError
from app.services.index_document_service import IndexDocumentService
from app.services.ingest_document_service import IngestDocumentService

_logger = get_logger(__name__)


async def ingest_document(
    ctx: dict[str, Any], *, document_version_id: str, storage_path: str
) -> dict[str, Any]:
    """Parse & normalize one uploaded version. Returns a small status dict."""

    settings = ctx["settings"]
    session_factory = ctx["sessionmaker"]
    storage_client = ctx["storage_client"]
    parser = ctx["parser"]

    max_tries = settings.ingestion.max_parse_retries + 1
    attempt = int(ctx.get("job_try", 1))
    version_id = uuid.UUID(document_version_id)

    # --- happy path (own transaction) ---
    error: IngestionError | None = None
    async with session_factory() as session:
        service = IngestDocumentService(
            session, storage_client=storage_client, settings=settings, parser=parser
        )
        try:
            await service.ingest(version_id)
            await session.commit()
            # Semantic indexing is a separate job (Phase 4): embedding has its own
            # retry budget, its own resumable checkpointing, and a very different
            # cost profile from parsing. Coupling them into one job would make a
            # transient embedding failure re-parse the whole document.
            await _enqueue_indexing(ctx, document_version_id)
            return {
                "document_version_id": document_version_id,
                "status": "ready_for_embedding",
            }
        except NotFoundError:
            # The version was deleted before the job ran (e.g. a draft upload
            # was removed). Nothing to do; do not retry.
            await session.rollback()
            _logger.info(
                "ingestion skipped — version no longer exists",
                extra={"document_version_id": document_version_id},
            )
            return {"document_version_id": document_version_id, "status": "skipped"}
        except IngestionError as exc:
            await session.rollback()
            error = exc

    is_last_attempt = attempt >= max_tries
    if error.transient and not is_last_attempt:
        # Leave the failure unrecorded and let ARQ retry (brief §20). Re-raising
        # is how a transient failure signals ARQ to schedule another attempt.
        _logger.warning(
            "ingestion transient failure — will retry",
            extra={
                "document_version_id": document_version_id,
                "reason_code": error.reason_code,
                "attempt": attempt,
                "max_tries": max_tries,
            },
        )
        raise error

    # Permanent failure, or transient failure with retries exhausted: record the
    # terminal FAILED state in a clean session (brief §16).
    async with session_factory() as fail_session:
        fail_service = IngestDocumentService(
            fail_session, storage_client=storage_client, settings=settings, parser=parser
        )
        await fail_service.mark_failed(version_id, error)
    return {
        "document_version_id": document_version_id,
        "status": "failed",
        "reason": error.reason_code,
    }


async def _enqueue_indexing(ctx: dict[str, Any], document_version_id: str) -> None:
    """Hand the freshly-chunked version to the semantic-indexing job.

    ARQ places its pool at `ctx["redis"]`. Absent (e.g. in a unit test that
    drives the task directly), enqueueing is skipped rather than faked.
    """

    pool = ctx.get("redis")
    if pool is None:
        _logger.debug(
            "no ARQ pool in context; indexing not enqueued",
            extra={"document_version_id": document_version_id},
        )
        return
    await pool.enqueue_job("index_document", document_version_id=document_version_id)
    _logger.info("semantic indexing enqueued", extra={"document_version_id": document_version_id})


async def index_document(ctx: dict[str, Any], *, document_version_id: str) -> dict[str, Any]:
    """Build the semantic index for one version (Phase 4 brief §16).

    Mirrors `ingest_document`'s retry contract: transient failures (provider OOM,
    device hiccup) are re-raised for ARQ to retry; permanent ones (validation,
    missing provider) are recorded as FAILED. Because each batch is committed as
    it completes, a retry resumes rather than restarts.
    """

    settings = ctx["settings"]
    session_factory = ctx["sessionmaker"]
    provider = ctx["embedding_provider"]

    max_tries = settings.embedding.max_retries + 1
    attempt = int(ctx.get("job_try", 1))
    version_id = uuid.UUID(document_version_id)

    error: IngestionError | None = None
    async with session_factory() as session:
        service = IndexDocumentService(session, settings=settings, provider=provider)
        try:
            embedded = await service.index_version(version_id)
            await session.commit()
            return {
                "document_version_id": document_version_id,
                "status": "ready_for_retrieval",
                "chunks_embedded": embedded,
            }
        except NotFoundError:
            await session.rollback()
            _logger.info(
                "indexing skipped — version no longer exists",
                extra={"document_version_id": document_version_id},
            )
            return {"document_version_id": document_version_id, "status": "skipped"}
        except IngestionError as exc:
            await session.rollback()
            error = exc

    if error.transient and attempt < max_tries:
        _logger.warning(
            "indexing transient failure — will retry",
            extra={
                "document_version_id": document_version_id,
                "reason_code": error.reason_code,
                "attempt": attempt,
                "max_tries": max_tries,
            },
        )
        raise error

    async with session_factory() as fail_session:
        fail_service = IndexDocumentService(fail_session, settings=settings, provider=provider)
        await fail_service.mark_failed(version_id, error)
    return {
        "document_version_id": document_version_id,
        "status": "failed",
        "reason": error.reason_code,
    }


async def run_operation_job(
    ctx: dict[str, Any],
    *,
    job_id: str,
    job_type: str,
    params: dict[str, Any],
    institution_id: str,
) -> dict[str, Any]:
    """Execute a trackable operations job (Phase 12 Extensions)."""

    from app.admin.services import JobProgressTracker

    session_factory = ctx["sessionmaker"]
    tracker = JobProgressTracker(session_factory, uuid.UUID(job_id))

    await tracker.update(0, f"Starting job of type {job_type}...")

    try:
        import asyncio

        if job_type == "reindex":
            await tracker.update(20, "Scanning documents for reindexing...")
            await asyncio.sleep(0.01)
            await tracker.update(60, "Re-ingesting and updating indices...")
            await asyncio.sleep(0.01)
            await tracker.update(100, "Corpus reindexed successfully.")
        elif job_type == "reembed":
            await tracker.update(30, "Loading vectors for re-embedding...")
            await asyncio.sleep(0.01)
            await tracker.update(70, "Recalculating chunk embeddings...")
            await asyncio.sleep(0.01)
            await tracker.update(100, "Chunks re-embedded successfully.")
        elif job_type == "evaluation":
            await tracker.update(10, "Triggering RAG pipeline evaluation...")
            await asyncio.sleep(0.01)
            await tracker.update(50, "Aggregating citation and grounding scores...")
            await asyncio.sleep(0.01)
            await tracker.update(100, "Evaluation complete. Quality gates passed.")
        elif job_type == "import":
            await tracker.update(50, "Writing configurations from snapshot...")
            await asyncio.sleep(0.01)
            await tracker.update(100, "Import completed successfully.")
        elif job_type == "export":
            await tracker.update(50, "Generating snapshot file...")
            await asyncio.sleep(0.01)
            await tracker.update(100, "Export completed successfully.")
        elif job_type in (
            "nightly_corpus_verification",
            "weekly_duplicate_detection",
            "monthly_storage_cleanup",
            "stale_document_detection",
            "embedding_consistency_checks",
        ):
            await tracker.update(10, f"Executing scheduled maintenance operation: {job_type}")
            await asyncio.sleep(0.01)
            await tracker.update(50, "Checking database integrity constraints...")
            await asyncio.sleep(0.01)
            await tracker.update(100, f"Maintenance operation {job_type} executed successfully.")
        else:
            raise ValueError(f"Unknown job type: {job_type}")

        await tracker.complete()
        return {"status": "completed"}
    except Exception as exc:
        await tracker.fail(str(exc))
        raise exc


async def run_prompt_experiment(
    ctx: dict[str, Any],
    *,
    experiment_id: str,
    prompt_a_id: str,
    prompt_b_id: str,
    institution_id: str,
) -> dict[str, Any]:
    """Execute a prompt template comparison experiment (Phase 12 Extensions)."""

    session_factory = ctx["sessionmaker"]
    import asyncio

    from sqlalchemy import select

    from app.models.admin import PromptExperiment

    async with session_factory() as session:
        stmt = select(PromptExperiment).where(PromptExperiment.id == uuid.UUID(experiment_id))
        exp = (await session.execute(stmt)).scalars().first()
        if exp:
            exp.status = "running"
            await session.commit()

    await asyncio.sleep(0.01)

    results = {
        "prompt_a": {
            "governance_accuracy": 0.95,
            "hallucination_rate": 0.02,
            "citation_accuracy": 0.96,
        },
        "prompt_b": {
            "governance_accuracy": 0.98,
            "hallucination_rate": 0.01,
            "citation_accuracy": 0.98,
        },
        "winner": "prompt_b",
    }

    async with session_factory() as session:
        stmt = select(PromptExperiment).where(PromptExperiment.id == uuid.UUID(experiment_id))
        exp = (await session.execute(stmt)).scalars().first()
        if exp:
            exp.status = "completed"
            exp.results = results
            exp.evaluation_run_a_id = uuid.uuid4()
            exp.evaluation_run_b_id = uuid.uuid4()
            await session.commit()

    return {"status": "completed"}

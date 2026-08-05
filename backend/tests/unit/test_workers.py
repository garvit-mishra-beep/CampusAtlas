"""app.workers.settings — worker wiring (Phase 3B).

The job's runtime behaviour is covered by tests/integration/test_worker_task.py
(it needs a DB + fakes); here we assert the static ARQ configuration and the
resource-provisioning lifecycle hooks.
"""

from __future__ import annotations

import pytest

from tests.conftest import DOCLING_CORE_AVAILABLE

pytestmark = pytest.mark.asyncio


def test_worker_settings_registers_pipeline_jobs() -> None:
    from app.workers.settings import WorkerSettings
    from app.workers.tasks import index_document, ingest_document, run_operation_job, run_prompt_experiment

    # Ingestion and semantic indexing are separate jobs: each has its own retry
    # budget, and a transient embedding failure must not re-parse the document.
    assert WorkerSettings.functions == [ingest_document, index_document, run_operation_job, run_prompt_experiment]
    # max_tries = configured retries + the initial attempt.
    assert WorkerSettings.max_tries >= 1
    assert WorkerSettings.redis_settings is not None


@pytest.mark.skipif(not DOCLING_CORE_AVAILABLE, reason="docling_core not installed")
async def test_startup_provisions_ctx_and_shutdown_disposes() -> None:
    from app.workers.settings import shutdown, startup

    ctx: dict = {}
    try:
        await startup(ctx)
        assert ctx["parser"].name == "docling"
        # Constructed, but weights are NOT loaded until the first batch.
        assert ctx["embedding_provider"].name == "BAAI/bge-m3"
        assert ctx["settings"] is not None
        assert ctx["sessionmaker"] is not None
        assert ctx["storage_client"] is not None
    finally:
        await shutdown(ctx)

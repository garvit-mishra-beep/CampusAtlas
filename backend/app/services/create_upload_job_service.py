"""Ingestion job creation — the only thing this phase queues (brief §7).

Job payload is exactly `document_version_id` + `storage_path`, nothing else —
workers in this phase only verify delivery; they do not parse, chunk, or
embed (see app.workers.tasks.ingest_document).
"""

from __future__ import annotations

import uuid

from arq.connections import ArqRedis
from arq.jobs import Job
from redis.exceptions import RedisError

from app.core.exceptions import AppError


class JobQueueError(AppError):
    """The ingestion job could not be enqueued (503) — the upload's storage
    and database writes must be rolled back when this happens (brief §8)."""

    code = "job_queue_error"
    status_code = 503


class CreateUploadJobService:
    def __init__(self, arq_pool: ArqRedis) -> None:
        self._pool = arq_pool

    async def enqueue(self, *, document_version_id: uuid.UUID, storage_path: str) -> Job:
        try:
            job = await self._pool.enqueue_job(
                "ingest_document",
                document_version_id=str(document_version_id),
                storage_path=storage_path,
            )
        except (RedisError, OSError) as exc:
            raise JobQueueError(f"Failed to enqueue ingestion job: {exc}") from exc
        if job is None:
            raise JobQueueError("Failed to enqueue ingestion job.")
        return job

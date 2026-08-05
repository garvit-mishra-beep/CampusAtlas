"""Unit tests for CreateUploadJobService (brief §7, §15 "Queue job created
successfully")."""

from __future__ import annotations

import uuid

import pytest
from app.services.create_upload_job_service import CreateUploadJobService, JobQueueError

from tests.conftest import FakeArqPool

pytestmark = pytest.mark.asyncio


async def test_enqueue_success_records_payload() -> None:
    pool = FakeArqPool()
    service = CreateUploadJobService(pool)
    version_id = uuid.uuid4()

    job = await service.enqueue(document_version_id=version_id, storage_path="documents/x/y.pdf")

    assert job is not None
    assert pool.enqueued == [
        {
            "function": "ingest_document",
            "document_version_id": str(version_id),
            "storage_path": "documents/x/y.pdf",
        }
    ]


async def test_enqueue_failure_raises_job_queue_error() -> None:
    pool = FakeArqPool()
    pool.fail_enqueue = True
    service = CreateUploadJobService(pool)

    with pytest.raises(JobQueueError):
        await service.enqueue(document_version_id=uuid.uuid4(), storage_path="documents/x/y.pdf")


async def test_redis_connection_error_wrapped_as_job_queue_error() -> None:
    from redis.exceptions import ConnectionError as RedisConnectionError

    pool = FakeArqPool()
    pool.raise_on_enqueue = RedisConnectionError("simulated connection loss")
    service = CreateUploadJobService(pool)

    with pytest.raises(JobQueueError):
        await service.enqueue(document_version_id=uuid.uuid4(), storage_path="documents/x/y.pdf")

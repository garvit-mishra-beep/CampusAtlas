"""StorageRepository tests against a fake MinIO client (brief §15 "Storage
Tests"). Real-MinIO connectivity is exercised only by the `/ready` probe path,
not here — no live MinIO is required to run this suite."""

from __future__ import annotations

import io

import pytest
from app.repositories.storage import StorageRepository

from tests.conftest import FakeMinioClient

pytestmark = pytest.mark.asyncio

BUCKET = "campusatlas-documents"


async def test_put_then_exists() -> None:
    client = FakeMinioClient()
    repo = StorageRepository(client, BUCKET)

    data = b"hello world"
    await repo.put("documents/a/b.pdf", io.BytesIO(data), len(data), content_type="application/pdf")

    assert await repo.exists("documents/a/b.pdf") is True
    assert client.objects[(BUCKET, "documents/a/b.pdf")] == data


async def test_exists_false_for_missing_object() -> None:
    client = FakeMinioClient()
    repo = StorageRepository(client, BUCKET)

    assert await repo.exists("documents/does/not/exist.pdf") is False


async def test_remove_is_idempotent() -> None:
    client = FakeMinioClient()
    repo = StorageRepository(client, BUCKET)

    # Removing an object that was never stored must not raise.
    await repo.remove("documents/never/stored.pdf")

    data = b"x"
    await repo.put("documents/a/b.pdf", io.BytesIO(data), len(data), content_type="application/pdf")
    await repo.remove("documents/a/b.pdf")
    assert await repo.exists("documents/a/b.pdf") is False
    # Second remove of the same (now-gone) object is still not an error.
    await repo.remove("documents/a/b.pdf")


async def test_put_creates_bucket_when_missing() -> None:
    client = FakeMinioClient(bucket_already_exists=False)
    repo = StorageRepository(client, BUCKET)

    await repo.put("documents/a/b.pdf", io.BytesIO(b"x"), 1, content_type="application/pdf")

    assert client.made_buckets == [BUCKET]
    assert await repo.exists("documents/a/b.pdf") is True


async def test_put_propagates_storage_failure() -> None:
    client = FakeMinioClient()
    client.fail_put = True
    repo = StorageRepository(client, BUCKET)

    with pytest.raises(OSError):
        await repo.put("documents/a/b.pdf", io.BytesIO(b"x"), 1, content_type="application/pdf")

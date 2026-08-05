"""Storage repository — persistence for uploaded file bytes in object storage.

Wraps the (synchronous) `minio` SDK behind `asyncio.to_thread` so the async
request path never blocks on it (ADR-002). Persistence only — no validation,
no checksum logic, no governance decisions; those live in the service layer
(app.services.store_document_service).
"""

from __future__ import annotations

import asyncio
from typing import BinaryIO

from minio import Minio
from minio.error import S3Error


class StorageRepository:
    def __init__(self, client: Minio, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    async def put(
        self,
        object_name: str,
        data: BinaryIO,
        length: int,
        *,
        content_type: str,
    ) -> None:
        """Stream `data` (already at position 0, exactly `length` bytes) into
        object storage under `object_name`. Ensures the bucket exists first
        (lazy, idempotent) — app startup deliberately does not require MinIO
        to be reachable (see app.core.storage), so bucket provisioning happens
        here, on the first real write."""

        await asyncio.to_thread(self._ensure_bucket)
        await asyncio.to_thread(
            self._client.put_object,
            self._bucket,
            object_name,
            data,
            length,
            content_type=content_type,
        )

    def _ensure_bucket(self) -> None:
        if not self._client.bucket_exists(self._bucket):
            self._client.make_bucket(self._bucket)

    async def remove(self, object_name: str) -> None:
        """Delete an object. Idempotent — a missing object is not an error,
        since this is also used as a compensating action after a partial
        failure where the object may or may not have been written."""

        try:
            await asyncio.to_thread(self._client.remove_object, self._bucket, object_name)
        except S3Error as exc:
            if exc.code != "NoSuchKey":
                raise

    async def exists(self, object_name: str) -> bool:
        try:
            await asyncio.to_thread(self._client.stat_object, self._bucket, object_name)
            return True
        except S3Error as exc:
            if exc.code == "NoSuchKey":
                return False
            raise

    async def get(self, object_name: str) -> bytes:
        """Download an object's full bytes. Used by the ingestion worker to
        fetch a stored file for parsing (Phase 3B brief §2). The `minio`
        response holds a live connection, so it is always closed/released."""

        def _read() -> bytes:
            response = self._client.get_object(self._bucket, object_name)
            try:
                return response.read()
            finally:
                response.close()
                response.release_conn()

        return await asyncio.to_thread(_read)

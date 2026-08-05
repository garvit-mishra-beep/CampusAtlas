"""Streaming checksum, duplicate detection, and object storage for uploads.

Checksum generation streams the file in fixed-size chunks (brief §5: "Never
load the entire file into memory") and duplicate detection runs *before* the
file is written to storage (brief §5: "Do not create duplicate storage").
"""

from __future__ import annotations

import hashlib

from fastapi import UploadFile
from minio import Minio
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document_version import DocumentVersion
from app.repositories.document_version import DocumentVersionRepository
from app.repositories.storage import StorageRepository

_CHUNK_SIZE = 1024 * 1024  # 1 MiB


class StoreDocumentService:
    def __init__(self, session: AsyncSession, storage_client: Minio, bucket: str) -> None:
        self._versions = DocumentVersionRepository(session)
        self._storage = StorageRepository(storage_client, bucket)

    async def hash_and_measure(self, file: UploadFile) -> tuple[str, int]:
        """SHA-256 + byte count over the full stream, one bounded chunk at a
        time. Leaves `file` positioned at 0 on return."""

        hasher = hashlib.sha256()
        size = 0
        await file.seek(0)
        while chunk := await file.read(_CHUNK_SIZE):
            hasher.update(chunk)
            size += len(chunk)
        await file.seek(0)
        return hasher.hexdigest(), size

    async def find_duplicate(self, checksum: str) -> DocumentVersion | None:
        return await self._versions.get_by_checksum(checksum)

    async def store(
        self, *, object_name: str, file: UploadFile, size: int, content_type: str
    ) -> None:
        """Streams `file` (positioned at 0) into object storage."""

        await self._storage.put(object_name, file.file, size, content_type=content_type)

    async def remove(self, object_name: str) -> None:
        """Compensating action — deletes a stored object after a downstream
        (DB or queue) failure, per the transaction rules in brief §8."""

        await self._storage.remove(object_name)

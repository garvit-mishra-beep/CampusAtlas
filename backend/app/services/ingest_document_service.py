"""IngestDocumentService — the ingestion pipeline orchestrator (brief §2, §20).

Drives the full workflow the worker executes for one uploaded version:

    PARSING → download → parse → NORMALIZING → normalize → metadata →
    quality-gate → persist structure → PARSED →
    CHUNKING → plan/chunk/validate/persist chunks → READY_FOR_EMBEDDING

Status transitions are committed as they happen (via ProcessingStatusService) so
progress is observable while the job runs. On failure the caller (the worker)
calls `mark_failed`, which records the reason and emits failure metrics. This
service never embeds or retrieves (Constraints) — it produces a
`NormalizedDocument`, a persisted structure, and a structured corpus of chunks.
"""

from __future__ import annotations

import time
import uuid
from pathlib import PurePosixPath

from minio import Minio
from minio.error import S3Error
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.ingestion import metrics
from app.ingestion.errors import IngestionError, StorageDownloadError
from app.ingestion.parser import DocumentParser, ParseSource
from app.ingestion.quality import validate_document_quality
from app.models.document_structure import DocumentStructure
from app.models.enums import ProcessingStatus
from app.repositories.document import DocumentRepository
from app.repositories.document_structure import DocumentStructureRepository
from app.repositories.document_version import DocumentVersionRepository
from app.repositories.storage import StorageRepository
from app.services.chunk_document_service import ChunkDocumentService
from app.services.metadata_extraction_service import MetadataExtractionService
from app.services.normalize_document_service import NormalizeDocumentService
from app.services.parse_document_service import ParseDocumentService
from app.services.processing_status_service import ProcessingStatusService

_logger = get_logger(__name__)


class IngestDocumentService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        storage_client: Minio,
        settings: Settings,
        parser: DocumentParser,
    ) -> None:
        self._session = session
        self._settings = settings
        self._versions = DocumentVersionRepository(session)
        self._documents = DocumentRepository(session)
        self._structures = DocumentStructureRepository(session)
        self._storage = StorageRepository(storage_client, settings.storage.bucket)
        self._status = ProcessingStatusService(session)
        self._parse = ParseDocumentService(parser)
        self._normalize = NormalizeDocumentService()
        self._metadata = MetadataExtractionService()
        self._chunking = ChunkDocumentService(session, settings=settings)

    async def ingest(self, version_id: uuid.UUID) -> DocumentStructure:
        """Run the pipeline for one version. Raises `IngestionError` (transient
        or permanent) or `NotFoundError`; the caller handles failure marking."""

        version = await self._versions.get_by_id(version_id)
        if version is None:
            raise NotFoundError(f"Document version {version_id} not found.")
        document = await self._documents.get_by_id(version.document_id)
        if document is None:  # pragma: no cover - FK guarantees this
            raise NotFoundError(f"Document {version.document_id} not found.")

        _logger.info("parsing started", extra={"document_version_id": str(version_id)})
        await self._status.mark(version_id, ProcessingStatus.PARSING)

        # --- download (transient on failure) ---
        content = await self._download(version.file_path)

        # --- parse ---
        parse_start = time.perf_counter()
        source = ParseSource(
            content=content,
            filename=version.original_filename,
            mime_type=version.mime_type,
            extension=PurePosixPath(version.file_path).suffix.lower(),
        )
        parsed = await self._parse.parse(
            source, timeout_seconds=self._settings.ingestion.parse_timeout_seconds
        )
        parse_ms = _elapsed_ms(parse_start)
        _logger.info(
            "parser finished",
            extra={
                "document_version_id": str(version_id),
                "duration_ms": parse_ms,
                "pages_processed": parsed.page_count,
                "tables_found": parsed.table_count,
                "headings_found": parsed.heading_count,
                "ocr_used": parsed.ocr_used,
            },
        )

        # --- normalize + metadata ---
        await self._status.mark(version_id, ProcessingStatus.NORMALIZING)
        _logger.info("normalization started", extra={"document_version_id": str(version_id)})
        normalize_start = time.perf_counter()
        normalized = self._normalize.normalize(parsed)
        normalized.metadata = self._metadata.extract(normalized, document=document, version=version)
        normalize_ms = _elapsed_ms(normalize_start)
        _logger.info(
            "normalization finished",
            extra={"document_version_id": str(version_id), "duration_ms": normalize_ms},
        )

        # --- quality gate (raises on empty / near-empty / malformed) ---
        validate_document_quality(
            normalized, min_text_chars=self._settings.ingestion.min_text_chars
        )

        # --- persist + PARSED (single commit) ---
        structure = await self._structures.upsert(
            document_version_id=version_id,
            normalized=normalized,
            parse_duration_ms=parse_ms,
            normalize_duration_ms=normalize_ms,
        )
        await self._status.mark(version_id, ProcessingStatus.PARSED)

        metrics.record_parse_metrics(
            document_version_id=str(version_id),
            parser_name=normalized.parser_name,
            success=True,
            duration_ms=parse_ms,
            pages=normalized.page_count,
            ocr_used=normalized.ocr_used,
            tables=normalized.table_count,
            headings=normalized.heading_count,
        )
        metrics.record_normalize_metrics(
            document_version_id=str(version_id), duration_ms=normalize_ms
        )
        _logger.info(
            "parsing succeeded",
            extra={
                "document_version_id": str(version_id),
                "pages_processed": normalized.page_count,
                "tables_found": normalized.table_count,
                "headings_found": normalized.heading_count,
            },
        )

        # --- corpus engineering (Phase 3C brief §16) ---
        await self._status.mark(version_id, ProcessingStatus.CHUNKING)
        chunk_count = await self._chunking.chunk_version(version_id)

        # Populate persisted knowledge graph relationships
        from app.services.graph_populator_service import GraphPopulatorService
        populator = GraphPopulatorService(self._session)
        await populator.populate_version_nodes(version_id)

        await self._status.mark(version_id, ProcessingStatus.READY_FOR_EMBEDDING)
        _logger.info(
            "ingestion completed — corpus ready for embedding",
            extra={"document_version_id": str(version_id), "chunk_count": chunk_count},
        )
        return structure

    async def mark_failed(self, version_id: uuid.UUID, error: IngestionError) -> None:
        """Record a permanent (or retries-exhausted) failure (brief §16)."""

        reason = f"{error.reason_code}: {error.message}"
        await self._status.mark(version_id, ProcessingStatus.FAILED, error=reason)
        metrics.record_parse_metrics(
            document_version_id=str(version_id),
            parser_name=self._settings.ingestion.parser_backend,
            success=False,
            duration_ms=0,
            pages=0,
            ocr_used=False,
            tables=0,
            headings=0,
            reason_code=error.reason_code,
        )
        _logger.warning(
            "parsing failed",
            extra={
                "document_version_id": str(version_id),
                "reason_code": error.reason_code,
                "transient": error.transient,
            },
        )

    async def _download(self, object_name: str) -> bytes:
        try:
            return await self._storage.get(object_name)
        except (S3Error, OSError) as exc:
            raise StorageDownloadError(
                f"Failed to download {object_name} from object storage: {exc}"
            ) from exc


def _elapsed_ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)

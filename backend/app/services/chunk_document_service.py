"""ChunkDocumentService — the corpus-engineering orchestrator (brief §16).

Runs the chunking half of ingestion for one already-parsed version:

    NormalizedDocument → plan → chunk → validate → finalize → persist

Ordering matters: `finalize` (chunk_index + parent–child wiring) runs AFTER
validation, so a dropped chunk can never orphan its children. Governance context
is assembled once and stamped onto every chunk (brief §12) — no chunk is written
without it.

No embeddings, no vectors (Constraints).
"""

from __future__ import annotations

import time
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.chunking import metrics
from app.chunking.errors import ChunkingError
from app.chunking.types import ChunkGovernance
from app.core.config import Settings
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.repositories.chunk import ChunkRepository
from app.repositories.document import DocumentRepository
from app.repositories.document_structure import DocumentStructureRepository
from app.repositories.document_version import DocumentVersionRepository
from app.services.chunk_persistence_service import ChunkPersistenceService
from app.services.chunk_planning_service import ChunkPlanningService
from app.services.chunk_validation_service import ChunkValidationService
from app.services.structural_chunking_service import StructuralChunkingService

_logger = get_logger(__name__)


class ChunkDocumentService:
    def __init__(self, session: AsyncSession, *, settings: Settings) -> None:
        self._settings = settings
        self._versions = DocumentVersionRepository(session)
        self._documents = DocumentRepository(session)
        self._structures = DocumentStructureRepository(session)
        self._planning = ChunkPlanningService()
        self._chunking = StructuralChunkingService(settings.chunking)
        self._validation = ChunkValidationService(settings.chunking)
        self._persistence = ChunkPersistenceService(ChunkRepository(session))

    async def chunk_version(self, version_id: uuid.UUID) -> int:
        """Build and persist the corpus for one version. Returns the chunk count.

        Raises `ChunkingError` (permanent) if the version has no parsed
        structure or produces no valid chunk.
        """

        version = await self._versions.get_by_id(version_id)
        if version is None:
            raise NotFoundError(f"Document version {version_id} not found.")
        document = await self._documents.get_by_id(version.document_id)
        if document is None:  # pragma: no cover - FK guarantees this
            raise NotFoundError(f"Document {version.document_id} not found.")

        structure = await self._structures.get_by_version_id(version_id)
        if structure is None:
            raise ChunkingError(f"Version {version_id} has no parsed structure to chunk.")

        version_ref = str(version_id)
        _logger.info("chunk planning started", extra={"document_version_id": version_ref})
        started = time.perf_counter()

        normalized = DocumentStructureRepository.to_normalized(structure)
        units = self._planning.plan(normalized)
        planned = self._chunking.chunk(units)
        _logger.info(
            "chunks created",
            extra={"document_version_id": version_ref, "chunk_count": len(planned)},
        )

        result = self._validation.validate(planned, document_version_id=version_ref)
        _logger.info(
            "chunks validated",
            extra={
                "document_version_id": version_ref,
                "valid_chunks": len(result.valid),
                "validation_failures": len(result.issues),
                "dropped_chunks": result.dropped_count,
            },
        )

        finalized = self._chunking.finalize(result.valid)
        governance = self._governance(document, version)
        await self._persistence.replace(governance=governance, planned=finalized)

        duration_ms = int((time.perf_counter() - started) * 1000)
        metrics.record_chunking_metrics(
            document_version_id=version_ref,
            chunks=finalized,
            issues=result.issues,
            duration_ms=duration_ms,
        )
        _logger.info(
            "chunks persisted; chunking completed",
            extra={
                "document_version_id": version_ref,
                "chunk_count": len(finalized),
                "duration_ms": duration_ms,
            },
        )
        return len(finalized)

    @staticmethod
    def _governance(document: Document, version: DocumentVersion) -> ChunkGovernance:
        return ChunkGovernance(
            document_id=document.id,
            document_version_id=version.id,
            institution_id=document.institution_id,
            department=document.department,
            language=document.language,
            source_priority=document.priority_tier,
            effective_date=version.effective_date,
            # Snapshot only — retrieval filters by joining document_versions.
            lifecycle_status_at_ingest=version.lifecycle_status,
        )

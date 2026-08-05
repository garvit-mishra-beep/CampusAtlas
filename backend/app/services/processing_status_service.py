"""ProcessingStatusService — persists ingestion status transitions (brief §15).

The single place `document_versions.processing_status` (and its failure reason)
is written, so status changes are logged uniformly and never silently dropped
(brief §16, §21). Status is a separate axis from governance lifecycle
(app.governance.lifecycle) and is intentionally not routed through the audit log
— it is operational telemetry, not a governance action.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.models.document_version import DocumentVersion
from app.models.enums import ProcessingStatus
from app.repositories.document_version import DocumentVersionRepository

_logger = get_logger(__name__)


class ProcessingStatusService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._versions = DocumentVersionRepository(session)

    async def mark(
        self,
        version_id: uuid.UUID,
        status: ProcessingStatus,
        *,
        error: str | None = None,
    ) -> DocumentVersion:
        """Transition a version to `status`, persisting `error` only on FAILED
        (and clearing any stale error otherwise)."""

        version = await self._versions.get_by_id(version_id)
        if version is None:
            raise NotFoundError(f"Document version {version_id} not found.")

        previous = version.processing_status
        version.processing_status = status
        version.processing_error = error if status is ProcessingStatus.FAILED else None
        await self._versions.flush()
        # Commit so each transition is durable and observable while the
        # (long-running) worker job is still in flight — status polling
        # (GET /api/v1/uploads/{id}) must see PARSING/NORMALIZING progress.
        await self._session.commit()

        _logger.info(
            "processing status updated",
            extra={
                "document_version_id": str(version_id),
                "from_status": previous.value,
                "to_status": status.value,
                "reason_code": error,
            },
        )
        return version

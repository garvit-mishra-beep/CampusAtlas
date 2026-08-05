"""Version & governance service — lifecycle transitions and their audit trail.

This is where the governance rules from docs/04 §3 are enforced:
  * versions are created as `draft` with a monotonic version number;
  * publish moves `draft → active` only when no active version exists;
  * replace atomically supersedes the current active and activates a draft
    (never a moment with two active versions);
  * retire moves `active → retired`.
Every lifecycle change writes an audit row in the same transaction (docs/03 §5).
Transition legality is delegated to `app.governance.lifecycle`.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.governance.lifecycle import ensure_transition_allowed
from app.models.document_version import DocumentVersion
from app.models.enums import AuditAction, AuditTargetType, LifecycleStatus
from app.repositories.audit import AuditRepository
from app.repositories.document import DocumentRepository
from app.repositories.document_version import DocumentVersionRepository
from app.services.inputs import VersionCreateInput


class VersionService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._documents = DocumentRepository(session)
        self._versions = DocumentVersionRepository(session)
        self._audit = AuditRepository(session)

    # --- reads ---------------------------------------------------------------

    async def list_versions(self, document_id: uuid.UUID) -> list[DocumentVersion]:
        await self._require_document(document_id)
        return await self._versions.list_by_document(document_id)

    async def get_version(self, document_id: uuid.UUID, version_id: uuid.UUID) -> DocumentVersion:
        return await self._require_version_in_document(document_id, version_id)

    # --- create --------------------------------------------------------------

    async def create_version(
        self, *, actor_id: uuid.UUID, document_id: uuid.UUID, data: VersionCreateInput
    ) -> DocumentVersion:
        """Register a new `draft` version with the next monotonic version number."""

        await self._require_document(document_id)
        next_number = await self._versions.get_max_version_number(document_id) + 1

        version = DocumentVersion(
            document_id=document_id,
            version_number=next_number,
            lifecycle_status=LifecycleStatus.DRAFT,
            effective_date=data.effective_date,
            file_path=data.file_path,
            original_filename=data.original_filename,
            mime_type=data.mime_type,
            checksum=data.checksum,
            file_size=data.file_size,
            uploaded_by=actor_id,
        )
        await self._versions.add(version)
        await self._audit.record(
            actor_id=actor_id,
            action=AuditAction.VERSION_CREATED,
            target_id=version.id,
            target_type=AuditTargetType.DOCUMENT_VERSION,
            metadata={"document_id": str(document_id), "version_number": next_number},
        )
        return version

    # --- lifecycle transitions ----------------------------------------------

    async def publish_version(
        self, *, actor_id: uuid.UUID, document_id: uuid.UUID, version_id: uuid.UUID
    ) -> DocumentVersion:
        """`draft → active`. Only permitted when the document has no active
        version (docs/04 §3.1); otherwise the caller must use `replace`."""

        version = await self._require_version_in_document(document_id, version_id)
        ensure_transition_allowed(version.lifecycle_status, LifecycleStatus.ACTIVE)

        existing_active = await self._versions.get_active_version(document_id)
        if existing_active is not None and existing_active.id != version.id:
            raise ConflictError(
                "Document already has an active version; use replace to supersede it."
            )

        version.lifecycle_status = LifecycleStatus.ACTIVE
        version.publication_date = datetime.now(UTC)
        await self._flush_guarding_active_uniqueness()

        await self._audit.record(
            actor_id=actor_id,
            action=AuditAction.VERSION_PUBLISHED,
            target_id=version.id,
            target_type=AuditTargetType.DOCUMENT_VERSION,
            metadata={"document_id": str(document_id)},
        )
        return version

    async def replace_version(
        self, *, actor_id: uuid.UUID, document_id: uuid.UUID, version_id: uuid.UUID
    ) -> DocumentVersion:
        """Atomically supersede the current active version and activate this
        draft (docs/04 §3.1 Replace). There is never a moment with two active
        versions: the old one is flushed to `superseded` before the new one is
        set `active`."""
        import time

        start_time = time.perf_counter()

        new_version = await self._require_version_in_document(document_id, version_id)
        ensure_transition_allowed(new_version.lifecycle_status, LifecycleStatus.ACTIVE)

        active = await self._versions.get_active_version(document_id)
        if active is None:
            raise ConflictError("Document has no active version to replace; use publish.")
        if active.id == new_version.id:
            raise ConflictError("A version cannot replace itself.")

        ensure_transition_allowed(active.lifecycle_status, LifecycleStatus.SUPERSEDED)

        # 1) Supersede the old active first, and flush so the partial unique
        #    index sees only zero active rows before we add the new one.
        active.lifecycle_status = LifecycleStatus.SUPERSEDED
        active.superseded_by = new_version.id
        await self._versions.flush()

        # 2) Activate the replacement.
        new_version.lifecycle_status = LifecycleStatus.ACTIVE
        new_version.publication_date = datetime.now(UTC)
        await self._flush_guarding_active_uniqueness()

        # Populate persisted lifecycle relation
        from app.services.graph_populator_service import GraphPopulatorService

        populator = GraphPopulatorService(self._session)
        await populator.populate_lifecycle_edges(
            source_version_id=new_version.id,
            target_version_id=active.id,
            relationship_type="SUPERSEDES",
        )

        await self._audit.record(
            actor_id=actor_id,
            action=AuditAction.VERSION_SUPERSEDED,
            target_id=active.id,
            target_type=AuditTargetType.DOCUMENT_VERSION,
            metadata={"document_id": str(document_id), "superseded_by": str(new_version.id)},
        )
        await self._audit.record(
            actor_id=actor_id,
            action=AuditAction.VERSION_PUBLISHED,
            target_id=new_version.id,
            target_type=AuditTargetType.DOCUMENT_VERSION,
            metadata={"document_id": str(document_id), "replaced": str(active.id)},
        )

        # Emit metrics
        from app.iam.metrics import record_version_replacement

        latency_ms = (time.perf_counter() - start_time) * 1000.0
        record_version_replacement(document_id, new_version.id, actor_id, latency_ms)

        return new_version

    async def retire_version(
        self, *, actor_id: uuid.UUID, document_id: uuid.UUID, version_id: uuid.UUID
    ) -> DocumentVersion:
        """`active → retired` without replacement (docs/04 §3.1)."""

        version = await self._require_version_in_document(document_id, version_id)
        ensure_transition_allowed(version.lifecycle_status, LifecycleStatus.RETIRED)

        version.lifecycle_status = LifecycleStatus.RETIRED
        await self._versions.flush()

        await self._audit.record(
            actor_id=actor_id,
            action=AuditAction.VERSION_RETIRED,
            target_id=version.id,
            target_type=AuditTargetType.DOCUMENT_VERSION,
            metadata={"document_id": str(document_id)},
        )
        return version

    # --- helpers -------------------------------------------------------------

    async def _require_document(self, document_id: uuid.UUID) -> None:
        if await self._documents.get_by_id(document_id) is None:
            raise NotFoundError(f"Document {document_id} not found.")

    async def _require_version_in_document(
        self, document_id: uuid.UUID, version_id: uuid.UUID
    ) -> DocumentVersion:
        version = await self._versions.get_by_id(version_id)
        if version is None or version.document_id != document_id:
            raise NotFoundError(f"Version {version_id} not found for document {document_id}.")
        return version

    async def _flush_guarding_active_uniqueness(self) -> None:
        """Flush, translating the partial-unique-index violation (two active
        versions) into a clean domain conflict — the DB-level backstop for the
        one-active-version rule (docs/04 §1.2)."""
        try:
            await self._versions.flush()
        except IntegrityError as exc:  # pragma: no cover - defensive backstop
            raise ConflictError("Only one active version per document is allowed.") from exc

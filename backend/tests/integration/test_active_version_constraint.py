"""Schema-level backstop: the partial unique index rejects two active versions.

This bypasses the service layer deliberately to prove the invariant is enforced
by the database (docs/04 §1.2), not just by application logic.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from app.models.document_version import DocumentVersion
from app.models.enums import LifecycleStatus
from sqlalchemy.exc import IntegrityError

from tests.integration.helpers import SAMPLE_CHECKSUM, make_document

pytestmark = pytest.mark.asyncio


def _active_version(document_id, uploaded_by, number: int) -> DocumentVersion:
    return DocumentVersion(
        document_id=document_id,
        version_number=number,
        lifecycle_status=LifecycleStatus.ACTIVE,
        effective_date=datetime(2026, 1, 1, tzinfo=UTC),
        file_path=f"docs/v{number}.pdf",
        original_filename=f"v{number}.pdf",
        mime_type="application/pdf",
        checksum=SAMPLE_CHECKSUM,
        file_size=1_024,
        uploaded_by=uploaded_by,
    )


async def test_two_active_versions_rejected_by_partial_unique_index(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)

    db_session.add(_active_version(doc.id, admin_user.id, 1))
    await db_session.flush()

    db_session.add(_active_version(doc.id, admin_user.id, 2))
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_duplicate_version_number_rejected(db_session, admin_user) -> None:
    doc = await make_document(db_session, actor_id=admin_user.id)
    db_session.add(_active_version(doc.id, admin_user.id, 1))
    await db_session.flush()
    # Same (document_id, version_number) violates the unique constraint. Use a
    # draft so it is the version-number constraint that trips, not the active one.
    dup = _active_version(doc.id, admin_user.id, 1)
    dup.lifecycle_status = LifecycleStatus.DRAFT
    db_session.add(dup)
    with pytest.raises(IntegrityError):
        await db_session.flush()

"""Postgres-backed smoke test — runs only when TEST_DATABASE_URL is set.

Verifies the models work on real Postgres (native enums, JSONB, the partial
unique index) — fidelity SQLite cannot fully guarantee. Skipped locally where no
Postgres is available; exercised in CI against the `postgres` service. The
Alembic up/down migration is verified separately by a dedicated CI step.
"""

from __future__ import annotations

import os

import pytest
from sqlalchemy.exc import IntegrityError

pytestmark = pytest.mark.asyncio

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL (Postgres) not set"),
]


@pytest.fixture
async def pg_engine():
    import app.models  # noqa: F401
    from app.db.base import Base
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(TEST_DATABASE_URL, poolclass=None)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


async def test_governance_flow_on_postgres(pg_engine) -> None:
    from datetime import UTC, datetime

    from app.models.document_version import DocumentVersion
    from app.models.enums import LifecycleStatus, UserRole
    from app.models.user import User
    from app.services.version_service import VersionService
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from tests.integration.helpers import make_document, make_version

    factory = async_sessionmaker(pg_engine, expire_on_commit=False)
    async with factory() as session:
        admin = User(email="a@uni.edu", full_name="A", role=UserRole.ADMIN, is_active=True)
        session.add(admin)
        await session.flush()

        doc = await make_document(session, actor_id=admin.id)
        v1 = await make_version(session, actor_id=admin.id, document_id=doc.id)
        await VersionService(session).publish_version(
            actor_id=admin.id, document_id=doc.id, version_id=v1.id
        )
        await session.commit()

    # Partial unique index enforced on real Postgres.
    async with factory() as session:
        dup = DocumentVersion(
            document_id=doc.id,
            version_number=2,
            lifecycle_status=LifecycleStatus.ACTIVE,
            effective_date=datetime(2026, 1, 1, tzinfo=UTC),
            file_path="x.pdf",
            original_filename="x.pdf",
            mime_type="application/pdf",
            checksum="a" * 64,
            file_size=1_024,
            uploaded_by=admin.id,
        )
        session.add(dup)
        with pytest.raises(IntegrityError):
            await session.flush()

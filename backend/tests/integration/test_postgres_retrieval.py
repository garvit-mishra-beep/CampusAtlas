"""Postgres-only retrieval tests — the REAL pgvector operators + HNSW.

The SQLite suite covers the pipeline (governance, fusion, validation) via the
Python similarity fallback. This suite proves the part only Postgres can: that
dense ordering uses `<=>` (cosine) and sparse ordering uses `<#>` (inner
product) against the native `vector`/`sparsevec` columns and their HNSW indexes,
with governance filtered in the same query.

Skipped unless TEST_DATABASE_URL points at Postgres (CI provides it).
"""

from __future__ import annotations

import asyncio
import os
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL (Postgres) not set"),
]


def _run_alembic_upgrade() -> None:
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture
async def pg_engine():
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=None)
    async with engine.begin() as conn:
        await conn.execute(text("DROP SCHEMA public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))
    await asyncio.to_thread(_run_alembic_upgrade)
    yield engine
    await engine.dispose()


async def _seed(engine):
    """Two active chunks with hand-picked vectors so the nearest neighbour is
    unambiguous, plus a superseded chunk that must never be retrieved."""
    from app.core.config import get_settings
    from app.models.chunk import Chunk
    from app.models.document import Document
    from app.models.document_version import DocumentVersion
    from app.models.enums import ChunkType, LifecycleStatus, SourceType, UserRole
    from app.models.user import User

    dim = get_settings().embedding.dense_dim
    institution = uuid.uuid4()
    factory = async_sessionmaker(engine, expire_on_commit=False)

    def _chunk(document, version, index, dense, sparse):
        body = f"clause {index}"
        return Chunk(
            document_id=document.id,
            document_version_id=version.id,
            chunk_index=index,
            section_path="1",
            section_heading="Rules",
            heading_path=["Rules"],
            chunk_type=ChunkType.RULE,
            content=body,
            start_element=index,
            end_element=index,
            references_section=[],
            institution_id=institution,
            department="Registrar",
            language="en",
            source_priority=2,
            effective_date=datetime(2026, 1, 1, tzinfo=UTC),
            lifecycle_status_at_ingest=version.lifecycle_status,
            char_count=len(body),
            token_estimate=3,
            content_hash=f"{index:064d}",
            dense_embedding=dense,
            sparse_embedding=sparse,
        )

    async with factory() as session:
        user = User(email="a@u.edu", full_name="A", role=UserRole.ADMIN, is_active=True)
        session.add(user)
        await session.flush()
        document = Document(
            title="Policy",
            source_type=SourceType.POLICY,
            priority_tier=2,
            institution_id=institution,
            department="Registrar",
            language="en",
            created_by=user.id,
        )
        session.add(document)
        await session.flush()

        active = DocumentVersion(
            document_id=document.id,
            version_number=1,
            lifecycle_status=LifecycleStatus.ACTIVE,
            effective_date=datetime(2026, 1, 1, tzinfo=UTC),
            file_path="a.pdf",
            original_filename="a.pdf",
            mime_type="application/pdf",
            checksum="a" * 64,
            file_size=1,
            uploaded_by=user.id,
        )
        superseded = DocumentVersion(
            document_id=document.id,
            version_number=0,
            lifecycle_status=LifecycleStatus.SUPERSEDED,
            effective_date=datetime(2025, 1, 1, tzinfo=UTC),
            file_path="b.pdf",
            original_filename="b.pdf",
            mime_type="application/pdf",
            checksum="b" * 64,
            file_size=1,
            uploaded_by=user.id,
        )
        session.add_all([active, superseded])
        await session.flush()

        near = [1.0] + [0.0] * (dim - 1)
        far = [0.0, 1.0] + [0.0] * (dim - 2)
        session.add_all(
            [
                _chunk(document, active, 1, near, {5: 0.9, 7: 0.4}),
                _chunk(document, active, 2, far, {11: 0.8}),
                _chunk(document, superseded, 3, near, {5: 0.95}),  # best match, but SUPERSEDED
            ]
        )
        await session.commit()
    return institution, dim


def _spec(institution, dim):
    from app.retrieval.types import MetadataFilter, RetrievalFilterSpec

    return RetrievalFilterSpec(
        institution_id=institution,
        as_of=datetime(2027, 1, 1, tzinfo=UTC),
        metadata=MetadataFilter(),
    )


async def test_dense_uses_pgvector_cosine_and_governance(pg_engine) -> None:
    from app.repositories.dense_retrieval import DenseRetrievalRepository

    institution, dim = await _seed(pg_engine)
    query = [1.0] + [0.0] * (dim - 1)
    factory = async_sessionmaker(pg_engine, expire_on_commit=False)
    async with factory() as session:
        results = await DenseRetrievalRepository(session).search(
            query, _spec(institution, dim), top_k=10
        )

    contents = [c.content for c, _ in results]
    # "clause 3" is the closest vector but its version is SUPERSEDED → excluded.
    assert "clause 3" not in contents
    assert contents[0] == "clause 1"  # nearest active neighbour, cosine ≈ 1
    assert results[0][1] == pytest.approx(1.0, abs=1e-5)


async def test_sparse_uses_pgvector_inner_product_and_governance(pg_engine) -> None:
    from app.repositories.sparse_retrieval import SparseRetrievalRepository

    institution, dim = await _seed(pg_engine)
    factory = async_sessionmaker(pg_engine, expire_on_commit=False)
    async with factory() as session:
        results = await SparseRetrievalRepository(session).search(
            {5: 1.0, 7: 1.0}, _spec(institution, dim), top_k=10
        )

    contents = [c.content for c, _ in results]
    assert "clause 3" not in contents  # superseded, though it has term 5
    assert contents[0] == "clause 1"  # highest inner product among active


async def test_full_pipeline_on_postgres(pg_engine) -> None:
    from app.core.config import get_settings
    from app.retrieval.types import RetrievalRequest
    from app.services.hybrid_retrieval_service import HybridRetrievalService

    from tests.embedding_fixtures import FakeEmbeddingProvider

    institution, dim = await _seed(pg_engine)

    class NearProvider(FakeEmbeddingProvider):
        async def embed_batch(self, texts):
            from app.embedding.provider import EmbeddingResult

            return [
                EmbeddingResult(
                    dense=[1.0] + [0.0] * (dim - 1), sparse={5: 1.0, 7: 1.0}, token_count=3
                )
                for _ in texts
            ]

    factory = async_sessionmaker(pg_engine, expire_on_commit=False)
    async with factory() as session:
        service = HybridRetrievalService(
            session, settings=get_settings(), provider=NearProvider(dense_dim=dim)
        )
        result = await service.retrieve(
            RetrievalRequest(query="attendance rule", institution_id=institution)
        )

    ids_content = [c.chunk.content for c in result.candidates]
    assert "clause 3" not in ids_content  # governance held through the full pipeline
    assert result.candidates[0].chunk.content == "clause 1"
    assert result.candidates[0].governance.active

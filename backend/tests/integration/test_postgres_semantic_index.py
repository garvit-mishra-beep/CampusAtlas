"""Postgres-only semantic-index tests — the real schema, not the SQLite stand-in.

Runs `alembic upgrade head` against a scratch database and asserts what only
Postgres can prove: native `vector`/`sparsevec` columns, a GENERATED `tsvector`
that cannot drift from `content`, and the HNSW/GIN indexes retrieval will need in
Phase 5.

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
    """Run migrations in a fresh thread — alembic's env.py calls asyncio.run()."""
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


async def _column_type(engine, column: str) -> str:
    async with engine.connect() as conn:
        result = await conn.execute(
            text(
                "SELECT format_type(a.atttypid, a.atttypmod) FROM pg_attribute a "
                "WHERE a.attrelid = 'chunks'::regclass AND a.attname = :c"
            ),
            {"c": column},
        )
        return result.scalar_one()


# --- schema -----------------------------------------------------------------


async def test_embedding_columns_are_native_pgvector_types(pg_engine) -> None:
    from app.core.config import get_settings

    settings = get_settings().embedding
    assert await _column_type(pg_engine, "dense_embedding") == f"vector({settings.dense_dim})"
    assert await _column_type(pg_engine, "sparse_embedding") == f"sparsevec({settings.sparse_dim})"
    assert await _column_type(pg_engine, "search_vector") == "tsvector"


async def test_search_vector_is_a_generated_column(pg_engine) -> None:
    """FTS is produced by the database from the row, so it cannot drift from
    `content` (brief §9 — consistency enforced by the schema, not by code)."""
    async with pg_engine.connect() as conn:
        result = await conn.execute(
            text(
                "SELECT is_generated FROM information_schema.columns "
                "WHERE table_name = 'chunks' AND column_name = 'search_vector'"
            )
        )
        assert result.scalar_one() == "ALWAYS"


async def test_semantic_indexes_exist(pg_engine) -> None:
    async with pg_engine.connect() as conn:
        result = await conn.execute(
            text("SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'chunks'")
        )
        indexes = {row[0]: row[1] for row in result}

    assert "hnsw" in indexes["ix_chunks_dense_embedding_hnsw"]
    assert "vector_cosine_ops" in indexes["ix_chunks_dense_embedding_hnsw"]
    # Sparse takes HNSW with sparsevec_ip_ops — GIN cannot index sparsevec (ADR-006).
    assert "hnsw" in indexes["ix_chunks_sparse_embedding_hnsw"]
    assert "sparsevec_ip_ops" in indexes["ix_chunks_sparse_embedding_hnsw"]
    assert "gin" in indexes["ix_chunks_search_vector_gin"]
    assert "ix_chunks_embedding_reuse" in indexes


# --- behaviour --------------------------------------------------------------


async def _seed_chunk(engine, *, content: str, heading: str) -> uuid.UUID:
    from app.core.config import get_settings
    from app.models.chunk import Chunk
    from app.models.document import Document
    from app.models.document_version import DocumentVersion
    from app.models.enums import ChunkType, LifecycleStatus, SourceType, UserRole
    from app.models.user import User

    settings = get_settings().embedding
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        user = User(email="a@uni.edu", full_name="A", role=UserRole.ADMIN, is_active=True)
        session.add(user)
        await session.flush()

        document = Document(
            title="Attendance Policy",
            source_type=SourceType.POLICY,
            priority_tier=2,
            institution_id=uuid.uuid4(),
            department="Registrar",
            language="en",
            created_by=user.id,
        )
        session.add(document)
        await session.flush()

        version = DocumentVersion(
            document_id=document.id,
            version_number=1,
            lifecycle_status=LifecycleStatus.DRAFT,
            effective_date=datetime(2026, 1, 1, tzinfo=UTC),
            file_path="documents/x.pdf",
            original_filename="x.pdf",
            mime_type="application/pdf",
            checksum="a" * 64,
            file_size=1024,
            uploaded_by=user.id,
        )
        session.add(version)
        await session.flush()

        chunk = Chunk(
            document_id=document.id,
            document_version_id=version.id,
            chunk_index=0,
            section_path="1.1",
            section_heading=heading,
            heading_path=[heading],
            chunk_type=ChunkType.RULE,
            content=content,
            start_element=1,
            end_element=1,
            references_section=[],
            institution_id=document.institution_id,
            department=document.department,
            language=document.language,
            source_priority=document.priority_tier,
            effective_date=version.effective_date,
            lifecycle_status_at_ingest=version.lifecycle_status,
            char_count=len(content),
            token_estimate=10,
            content_hash="b" * 64,
            dense_embedding=[0.1] * settings.dense_dim,
            sparse_embedding={5: 0.9, 17: 0.4},
        )
        session.add(chunk)
        await session.commit()
        return chunk.id


async def test_vectors_and_generated_fts_round_trip(pg_engine) -> None:
    chunk_id = await _seed_chunk(
        pg_engine, content="Students must maintain attendance.", heading="Attendance"
    )

    from app.core.config import get_settings
    from app.models.chunk import Chunk

    settings = get_settings().embedding
    factory = async_sessionmaker(pg_engine, expire_on_commit=False)
    async with factory() as session:
        chunk = await session.get(Chunk, chunk_id)
        assert len(chunk.dense_embedding) == settings.dense_dim
        assert chunk.sparse_embedding == {5: 0.9, 17: 0.4}

        fts = await session.execute(
            text("SELECT search_vector::text FROM chunks WHERE id = :i"), {"i": chunk_id}
        )
        vector = fts.scalar_one()

    # Heading is weighted A, content C (brief §5).
    assert "'attendance':1A" in vector
    assert "'student':" in vector and "C" in vector


async def test_generated_fts_follows_content_changes(pg_engine) -> None:
    """The whole point of a generated column: no code path can leave FTS stale."""
    chunk_id = await _seed_chunk(pg_engine, content="Original clause.", heading="Rules")

    factory = async_sessionmaker(pg_engine, expire_on_commit=False)
    async with factory() as session:
        await session.execute(
            text("UPDATE chunks SET content = :c WHERE id = :i"),
            {"c": "Amended revaluation clause.", "i": chunk_id},
        )
        await session.commit()
        result = await session.execute(
            text("SELECT search_vector::text FROM chunks WHERE id = :i"), {"i": chunk_id}
        )
        vector = result.scalar_one()

    assert "revalu" in vector or "revaluation" in vector
    assert "original" not in vector

"""Fixtures for Phase 5 retrieval tests.

Seeds a governed, *indexed* corpus (documents → versions → embedded chunks) and
publishes it, so the retrieval engine has active, embedded evidence to find. Uses
the deterministic `FakeEmbeddingProvider`, so a query whose text equals a chunk's
embedded text is that chunk's nearest neighbour — retrieval ranking is testable
without BGE-M3.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.embedding.inputs import embedding_input
from app.models.enums import SourceType
from app.services.version_service import VersionService

from tests.embedding_fixtures import FakeEmbeddingProvider, make_chunk
from tests.integration.helpers import make_document, make_version

__all__ = [
    "FakeEmbeddingProvider",
    "embedding_input",
    "query_for",
    "seed_indexed_document",
]


async def seed_indexed_document(
    session,  # noqa: ANN001 - AsyncSession
    *,
    actor_id: uuid.UUID,
    texts: list[str],
    institution_id: uuid.UUID | None = None,
    department: str = "Registrar",
    language: str = "en",
    source_type: SourceType = SourceType.POLICY,
    priority_tier: int = 2,
    effective_date: datetime | None = None,
    publish: bool = True,
):
    """Create a document + version + embedded chunks; publish it by default so
    the version is ACTIVE and its chunks are retrievable."""

    doc = await make_document(
        session,
        actor_id=actor_id,
        institution_id=institution_id or uuid.uuid4(),
        department=department,
        language=language,
        source_type=source_type,
        priority_tier=priority_tier,
    )
    version = await make_version(
        session,
        actor_id=actor_id,
        document_id=doc.id,
        effective_date=effective_date or datetime(2026, 1, 1, tzinfo=UTC),
    )
    chunks = [
        make_chunk(document=doc, version=version, index=i, content=text, embedded=True)
        for i, text in enumerate(texts)
    ]
    session.add_all(chunks)
    await session.flush()
    if publish:
        await VersionService(session).publish_version(
            actor_id=actor_id, document_id=doc.id, version_id=version.id
        )
    return doc, version, chunks


def query_for(chunk) -> str:  # noqa: ANN001
    """The query text that makes `chunk` its own nearest neighbour (the embedded
    text is heading path + content)."""
    return embedding_input(chunk)

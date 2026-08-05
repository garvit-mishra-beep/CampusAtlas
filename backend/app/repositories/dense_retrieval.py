"""DenseRetrievalRepository — cosine kNN over `dense_embedding` (brief §2).

Postgres path (production): `ORDER BY dense_embedding <=> :q LIMIT :k`, served by
the HNSW `vector_cosine_ops` index (migration 0006). The governance + metadata
predicate is in the SAME query, so a superseded chunk is never in the candidate
pool (docs/04 §3.2, docs/05 §3.4).

SQLite path (tests only): the operator does not exist, so the governed
candidates are scored with `cosine_similarity` in Python. Production never takes
this branch.
"""

from __future__ import annotations

from sqlalchemy import Select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import Chunk
from app.repositories.retrieval import build_governed_select
from app.retrieval.similarity import cosine_similarity
from app.retrieval.types import RetrievalFilterSpec

_POSTGRES = "postgresql"


class DenseRetrievalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def search(
        self,
        query_vector: list[float],
        spec: RetrievalFilterSpec,
        *,
        top_k: int,
        threshold: float = 0.0,
    ) -> list[tuple[Chunk, float]]:
        """Governed cosine kNN. Returns (chunk, cosine_similarity) best-first."""

        base = build_governed_select(spec, require_dense=True)
        if self._session.get_bind().dialect.name == _POSTGRES:
            return await self._search_pgvector(base, query_vector, top_k, threshold)
        return await self._search_fallback(base, query_vector, top_k, threshold)

    async def _search_pgvector(
        self,
        base: Select[tuple[Chunk]],
        query_vector: list[float],
        top_k: int,
        threshold: float,
    ) -> list[tuple[Chunk, float]]:
        from pgvector.sqlalchemy import Vector
        from sqlalchemy import bindparam

        dim = len(query_vector)
        q = bindparam("q_dense", value=query_vector, type_=Vector(dim))
        distance = Chunk.dense_embedding.op("<=>", return_type=Chunk.dense_embedding.type)(q)
        # cosine_similarity = 1 - cosine_distance; threshold on similarity.
        stmt = base.add_columns((1 - distance).label("score"))
        if threshold > 0.0:
            stmt = stmt.where(distance <= (1.0 - threshold))
        stmt = stmt.order_by(distance).limit(top_k)
        rows = await self._session.execute(stmt)
        return [(row[0], float(row[1])) for row in rows.all()]

    async def _search_fallback(
        self,
        base: Select[tuple[Chunk]],
        query_vector: list[float],
        top_k: int,
        threshold: float,
    ) -> list[tuple[Chunk, float]]:
        rows = (await self._session.execute(base)).scalars().all()
        # require_dense=True guarantees non-null; the guard also satisfies typing.
        scored = [
            (chunk, cosine_similarity(chunk.dense_embedding, query_vector))
            for chunk in rows
            if chunk.dense_embedding is not None
        ]
        if threshold > 0.0:
            scored = [pair for pair in scored if pair[1] >= threshold]
        scored.sort(key=lambda pair: (-pair[1], str(pair[0].id)))
        return scored[:top_k]

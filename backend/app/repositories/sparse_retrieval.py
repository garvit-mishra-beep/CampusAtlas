"""SparseRetrievalRepository — inner-product kNN over `sparse_embedding` (brief §3).

Postgres path (production): `ORDER BY sparse_embedding <#> :q LIMIT :k`. pgvector's
`<#>` is the NEGATIVE inner product, so ordering ascending puts the highest
inner-product (best lexical match) first; the reported score negates it back.
Served by the HNSW `sparsevec_ip_ops` index (migration 0006), governance-filtered
in the same query (docs/05 §3.4).

SQLite path (tests only): scored with `sparse_dot` in Python.
"""

from __future__ import annotations

from sqlalchemy import Select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import Chunk
from app.repositories.retrieval import build_governed_select
from app.retrieval.similarity import sparse_dot
from app.retrieval.types import RetrievalFilterSpec

_POSTGRES = "postgresql"


class SparseRetrievalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def search(
        self,
        query_sparse: dict[int, float],
        spec: RetrievalFilterSpec,
        *,
        top_k: int,
    ) -> list[tuple[Chunk, float]]:
        """Governed inner-product kNN. Returns (chunk, inner_product) best-first.

        An empty query sparse vector matches nothing (there is no lexical signal
        to score against) — returned as an empty list, not an error.
        """
        if not query_sparse:
            return []

        base = build_governed_select(spec, require_sparse=True)
        if self._session.get_bind().dialect.name == _POSTGRES:
            return await self._search_pgvector(base, query_sparse, top_k)
        return await self._search_fallback(base, query_sparse, top_k)

    async def _search_pgvector(
        self, base: Select[tuple[Chunk]], query_sparse: dict[int, float], top_k: int
    ) -> list[tuple[Chunk, float]]:
        from pgvector import SparseVector as PgSparseVector
        from pgvector.sqlalchemy import SPARSEVEC
        from sqlalchemy import bindparam

        dim = Chunk.sparse_embedding.type.dim  # configured sparse vocabulary size
        value = PgSparseVector({int(k): float(v) for k, v in query_sparse.items()}, dim)
        q = bindparam("q_sparse", value=value, type_=SPARSEVEC(dim))
        neg_ip = Chunk.sparse_embedding.op("<#>", return_type=Chunk.sparse_embedding.type)(q)
        stmt = base.add_columns((-neg_ip).label("score")).order_by(neg_ip).limit(top_k)
        rows = await self._session.execute(stmt)
        return [(row[0], float(row[1])) for row in rows.all()]

    async def _search_fallback(
        self, base: Select[tuple[Chunk]], query_sparse: dict[int, float], top_k: int
    ) -> list[tuple[Chunk, float]]:
        rows = (await self._session.execute(base)).scalars().all()
        # require_sparse=True guarantees non-null; the guard also satisfies typing.
        scored = [
            (chunk, sparse_dot(chunk.sparse_embedding, query_sparse))
            for chunk in rows
            if chunk.sparse_embedding is not None
        ]
        scored = [pair for pair in scored if pair[1] > 0.0]
        scored.sort(key=lambda pair: (-pair[1], str(pair[0].id)))
        return scored[:top_k]

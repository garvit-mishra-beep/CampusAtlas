"""SparseRetrievalService — the sparse leg (brief §3, §11)."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.sparse_retrieval import SparseRetrievalRepository
from app.retrieval.types import Hit, RetrievalFilterSpec, RetrievalLeg


class SparseRetrievalService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = SparseRetrievalRepository(session)

    async def retrieve(
        self,
        query_sparse: dict[int, float],
        spec: RetrievalFilterSpec,
        *,
        top_k: int,
    ) -> list[Hit]:
        pairs = await self._repo.search(query_sparse, spec, top_k=top_k)
        return [
            Hit(chunk=chunk, score=score, rank=rank, leg=RetrievalLeg.SPARSE)
            for rank, (chunk, score) in enumerate(pairs, start=1)
        ]

"""DenseRetrievalService — the dense leg (brief §2, §11).

Takes an already-embedded query (embedding happens once, upstream, so both legs
share one model pass) and returns ranked `Hit`s. Ranks are assigned here, 1-indexed
in similarity order, exactly as RRF expects.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.dense_retrieval import DenseRetrievalRepository
from app.retrieval.types import Hit, RetrievalFilterSpec, RetrievalLeg


class DenseRetrievalService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = DenseRetrievalRepository(session)

    async def retrieve(
        self,
        query_vector: list[float],
        spec: RetrievalFilterSpec,
        *,
        top_k: int,
        threshold: float = 0.0,
    ) -> list[Hit]:
        pairs = await self._repo.search(query_vector, spec, top_k=top_k, threshold=threshold)
        return [
            Hit(chunk=chunk, score=score, rank=rank, leg=RetrievalLeg.DENSE)
            for rank, (chunk, score) in enumerate(pairs, start=1)
        ]

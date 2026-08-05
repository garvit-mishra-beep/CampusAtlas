"""Deterministic fake cross-encoder + helpers for Phase 6 tests.

The reranking pipeline (preparation, batching, calibration, dedup, diversity,
validation, orchestration, API) must be testable without torch or model weights.
`FakeCrossEncoderProvider` scores a (query, passage) pair by token overlap, so a
passage that shares more of the query's terms scores higher — deterministic, and
enough structure to assert that the right candidate is promoted to rank 1.

Failure switches (`unavailable`, `fail`, `delay_s`) drive the degradation and
fallback paths (brief §21).
"""

from __future__ import annotations

import asyncio
import uuid
from types import SimpleNamespace

from app.core.config import Settings, get_settings
from app.reranking.errors import BatchInferenceError, ModelUnavailableError
from app.reranking.provider import CrossEncoderProvider, RerankPair
from app.reranking.types import RerankCandidate
from app.retrieval.types import RetrievalCandidate


def _tokens(text: str) -> set[str]:
    return {t for t in text.lower().split() if t}


class FakeCrossEncoderProvider(CrossEncoderProvider):
    def __init__(
        self,
        *,
        unavailable: bool = False,
        fail: bool = False,
        delay_s: float = 0.0,
        model: str = "fake-reranker",
    ) -> None:
        self._unavailable = unavailable
        self._fail = fail
        self._delay_s = delay_s
        self._model = model
        self.calls = 0
        self.scored: list[RerankPair] = []
        self.warmed = False

    @property
    def name(self) -> str:
        return self._model

    @property
    def version(self) -> str:
        return "1"

    async def warmup(self) -> None:
        self.warmed = True

    async def health_check(self) -> bool:
        return not self._unavailable

    async def score_batch(self, pairs: list[RerankPair]) -> list[float]:
        self.calls += 1
        if self._unavailable:
            raise ModelUnavailableError("fake reranker unavailable")
        if self._fail:
            raise BatchInferenceError("fake reranker inference failure")
        if self._delay_s:
            await asyncio.sleep(self._delay_s)
        self.scored.extend(pairs)
        scores: list[float] = []
        for pair in pairs:
            q, p = _tokens(pair.query), _tokens(pair.passage)
            overlap = len(q & p)
            # Center around 0 so sigmoid spreads scores across (0, 1).
            scores.append(float(overlap) - 1.0)
        return scores


def make_rerank_candidate(
    *,
    content: str = "text",
    content_hash: str | None = None,
    chunk_id: uuid.UUID | None = None,
    version_id: uuid.UUID | None = None,
    document_id: uuid.UUID | None = None,
    start: int = 0,
    end: int = 0,
    dense: list[float] | None = None,
    score: float = 0.5,
    confidence: float = 0.5,
    original_rank: int = 1,
    rrf_score: float = 0.1,
) -> RerankCandidate:
    """A lightweight RerankCandidate for pure-function unit tests.

    Uses a `SimpleNamespace` chunk: the pure dedup/diversity functions only read
    plain attributes, so a full ORM `Chunk` is unnecessary here (the integration
    tests exercise real chunks end-to-end)."""
    chunk = SimpleNamespace(
        id=chunk_id or uuid.uuid4(),
        content=content,
        content_hash=content_hash if content_hash is not None else content,
        document_id=document_id or uuid.uuid4(),
        document_version_id=version_id or uuid.uuid4(),
        section_path="1",
        section_heading=None,
        heading_path=[],
        page_start=None,
        page_end=None,
        start_element=start,
        end_element=end,
        dense_embedding=dense,
    )
    inner = RetrievalCandidate(
        chunk=chunk,  # type: ignore[arg-type]
        rrf_score=rrf_score,
        final_rank=original_rank,
    )
    return RerankCandidate(
        candidate=inner,
        cross_encoder_score=score,
        confidence=confidence,
        original_rank=original_rank,
        original_rrf_score=rrf_score,
    )


def reranking_settings(**overrides: object) -> Settings:
    """A settings object with reranking enabled (and any overrides applied)."""
    base = get_settings()
    rerank = base.reranking.model_copy(update={"enabled": True, **overrides})
    return base.model_copy(update={"reranking": rerank})

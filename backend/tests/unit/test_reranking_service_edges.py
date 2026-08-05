"""Thin-service edge cases: empty inputs + wrapper delegation."""

from __future__ import annotations

import pytest
from app.repositories.inference import InferenceRepository
from app.services.batch_inference_service import BatchInferenceService
from app.services.cross_encoder_service import CrossEncoderService
from app.services.diversity_service import DiversityService
from app.services.duplicate_suppression_service import DuplicateSuppressionService

from tests.reranking_fixtures import FakeCrossEncoderProvider, make_rerank_candidate

pytestmark = pytest.mark.asyncio


async def test_cross_encoder_scores_nothing_for_no_candidates() -> None:
    service = CrossEncoderService(
        BatchInferenceService(InferenceRepository(FakeCrossEncoderProvider()))
    )
    scores = await service.score("q", [], batch_size=8, timeout_ms=100, max_retries=0)
    assert scores == []


def test_diversity_service_delegates() -> None:
    cands = [make_rerank_candidate(content=f"c{i}", score=1.0 - i * 0.1) for i in range(3)]
    assert DiversityService().diversify(cands, lambda_=1.0, top_k=2) == cands[:2]


def test_duplicate_service_delegates() -> None:
    a = make_rerank_candidate(content_hash="same", score=0.9)
    b = make_rerank_candidate(content_hash="same", score=0.4)
    kept, removed = DuplicateSuppressionService().suppress([a, b])
    assert kept == [a]
    assert removed == [str(b.chunk.id)]

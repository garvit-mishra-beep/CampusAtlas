"""RerankValidationService: governance drop + citation fail-closed (brief §8)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from app.reranking.errors import RerankValidationError
from app.services.rerank_validation_service import RerankValidationService

from tests.reranking_fixtures import make_rerank_candidate


def test_keeps_governed_and_swaps_in_fresh_chunk() -> None:
    c = make_rerank_candidate(content="clause")
    fresh = SimpleNamespace(
        id=c.chunk.id,
        document_id=c.chunk.document_id,
        document_version_id=c.chunk.document_version_id,
        section_path="1",
    )
    valid, dropped = RerankValidationService().validate([c], governed={c.chunk.id: fresh})
    assert valid == [c]
    assert dropped == []
    assert c.candidate.chunk is fresh  # evidence is the live governed row


def test_drops_candidate_that_lost_governance() -> None:
    c = make_rerank_candidate(content="clause")
    valid, dropped = RerankValidationService().validate([c], governed={})
    assert valid == []
    assert dropped == [str(c.chunk.id)]


def test_raises_on_corrupt_citation_metadata() -> None:
    c = make_rerank_candidate(content="clause")
    c.candidate.chunk.document_id = None  # corrupt citation
    with pytest.raises(RerankValidationError):
        RerankValidationService().validate([c], governed={c.chunk.id: c.chunk})

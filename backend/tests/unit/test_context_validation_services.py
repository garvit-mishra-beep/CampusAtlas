"""EvidenceValidationService + CitationValidationService edges (brief §2, §11)."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from app.context.errors import CitationIntegrityError
from app.models.enums import ChunkType
from app.services.citation_validation_service import CitationValidationService
from app.services.evidence_validation_service import EvidenceValidationService

from tests.context_fixtures import make_block
from tests.reranking_fixtures import make_rerank_candidate


def _fresh(chunk_id, *, content="valid content"):
    return SimpleNamespace(
        id=chunk_id,
        content=content,
        document_id=uuid.uuid4(),
        document_version_id=uuid.uuid4(),
        section_path="1",
        chunk_type=ChunkType.PARAGRAPH,
    )


def test_evidence_rejected_when_not_governed() -> None:
    cand = make_rerank_candidate(content="x")
    valid, decisions = EvidenceValidationService().validate([cand], governed={})
    assert valid == []
    assert decisions[0].action == "rejected"


def test_evidence_rejected_when_content_empty() -> None:
    cand = make_rerank_candidate(content="x")
    governed = {cand.chunk.id: _fresh(cand.chunk.id, content="   ")}
    valid, decisions = EvidenceValidationService().validate([cand], governed=governed)
    assert valid == []
    assert "empty content" in decisions[0].detail


def test_valid_evidence_swaps_in_the_fresh_chunk() -> None:
    cand = make_rerank_candidate(content="x")
    fresh = _fresh(cand.chunk.id)
    valid, _ = EvidenceValidationService().validate([cand], governed={cand.chunk.id: fresh})
    assert len(valid) == 1
    assert valid[0].chunk is fresh  # live governed row, not the cached candidate chunk


def test_citation_validation_raises_on_incomplete() -> None:
    block = make_block(content="a", complete_citation=False)
    with pytest.raises(CitationIntegrityError):
        CitationValidationService().validate([block])


def test_citation_validation_passes_complete() -> None:
    block = make_block(content="a")
    decisions = CitationValidationService().validate([block])
    assert decisions[0].action == "validated"

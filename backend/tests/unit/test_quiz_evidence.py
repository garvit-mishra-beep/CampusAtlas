"""Quiz evidence adapter — QuizEvidence helpers, package adaptation, retriever wiring."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from app.learning.quiz_evidence import ContextEvidenceRetriever, QuizEvidence, evidence_from_package

from tests.learning_fakes import make_citation

pytestmark = pytest.mark.asyncio


def _evidence() -> QuizEvidence:
    c1 = make_citation(chunk_id="c1", document_version_id="v1")
    c2 = make_citation(chunk_id="c2", document_version_id="v2")
    return QuizEvidence(block_texts=["a", "b"], block_citations=[[c1], [c2]], sufficient=True)


def test_citation_for_resolves_in_range_and_none_out_of_range() -> None:
    ev = _evidence()
    assert ev.citation_for(1) is not None
    assert ev.citation_for(2) is not None
    assert ev.citation_for(3) is None  # out of range → never invents
    assert ev.citation_for(0) is None


def test_document_version_ids_are_deduped_and_sorted() -> None:
    c = make_citation(document_version_id="v1")
    ev = QuizEvidence(block_texts=["a", "b"], block_citations=[[c], [c]], sufficient=True)
    assert ev.document_version_ids == ["v1"]  # deduped


def test_evidence_from_package_extracts_texts_citations_and_sufficiency() -> None:
    cite = make_citation()
    package = SimpleNamespace(
        blocks=[SimpleNamespace(text="block one", citations=[cite])],
        sufficient=True,
    )
    ev = evidence_from_package(package)  # type: ignore[arg-type]
    assert ev.block_texts == ["block one"]
    assert ev.block_citations[0][0].chunk_id == cite.chunk_id
    assert ev.sufficient is True


def test_evidence_from_empty_package_is_insufficient() -> None:
    package = SimpleNamespace(blocks=[], sufficient=True)
    ev = evidence_from_package(package)  # type: ignore[arg-type]
    assert ev.sufficient is False  # no blocks → not sufficient


async def test_context_retriever_adapts_the_assembled_package() -> None:
    from app.core.config import get_settings

    from tests.embedding_fixtures import FakeEmbeddingProvider
    from tests.reranking_fixtures import FakeCrossEncoderProvider

    retriever = ContextEvidenceRetriever(
        None,  # type: ignore[arg-type]  # session unused until build() is called
        settings=get_settings(),
        embedding_provider=FakeEmbeddingProvider(),
        reranker_provider=FakeCrossEncoderProvider(),
    )
    cite = make_citation()

    async def _fake_build(_ctx: object) -> object:
        return SimpleNamespace(
            blocks=[SimpleNamespace(text="grounded evidence", citations=[cite])], sufficient=True
        )

    retriever._assembly = SimpleNamespace(build=_fake_build)  # type: ignore[assignment]
    evidence = await retriever.retrieve(topic="attendance", institution_id=uuid.uuid4())
    assert evidence.block_texts == ["grounded evidence"]
    assert evidence.sufficient is True

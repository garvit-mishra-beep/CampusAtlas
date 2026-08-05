"""ContextAssemblyService + ParentExpansionService (brief §2, §3, §14, §22)."""

from __future__ import annotations

import uuid

import pytest
from app.context.errors import EvidenceValidationError
from app.context.types import ContextRequest, ValidatedEvidence
from app.repositories.assembly import AssemblyRepository
from app.reranking.types import RerankRequest
from app.retrieval.types import RetrievalRequest
from app.services.context_assembly_service import ContextAssemblyService
from app.services.governance_filter_service import GovernanceFilterService
from app.services.parent_expansion_service import ParentExpansionService
from app.services.version_service import VersionService

from tests.embedding_fixtures import FakeEmbeddingProvider
from tests.reranking_fixtures import FakeCrossEncoderProvider
from tests.retrieval_fixtures import query_for, seed_indexed_document

pytestmark = pytest.mark.asyncio

TEXTS = [
    "Students must maintain 75% attendance in every course.",
    "Medical leave is exempt from the attendance requirement.",
    "The revaluation application window closes ten days after results.",
]


def _service(session, *, settings=None):
    from app.core.config import get_settings

    return ContextAssemblyService(
        session,
        settings=settings or get_settings(),
        embedding_provider=FakeEmbeddingProvider(),
        reranker_provider=FakeCrossEncoderProvider(),
    )


def _request(institution_id, query, **kw):
    return ContextRequest(
        rerank=RerankRequest(
            retrieval=RetrievalRequest(query=query, institution_id=institution_id)
        ),
        **kw,
    )


# --- assembly ---------------------------------------------------------------


async def test_builds_a_context_package(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    package = await _service(db_session).build(_request(doc.institution_id, query_for(chunks[0])))
    assert package.sufficient is True
    assert package.blocks
    assert package.blocks[0].chunk.id == chunks[0].id
    assert package.token_count > 0
    assert package.confidence > 0.0


async def test_every_block_has_a_complete_enriched_citation(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    package = await _service(db_session).build(_request(doc.institution_id, query_for(chunks[0])))
    assert package.citation_coverage == 1.0
    top = package.blocks[0].citation
    assert top.is_complete()
    assert top.document_title is not None  # enriched from the document row
    assert top.version_number is not None


async def test_is_deterministic(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    svc = _service(db_session)
    q = query_for(chunks[0])
    first = await svc.build(_request(doc.institution_id, q))
    second = await svc.build(_request(doc.institution_id, q))
    assert [b.chunk.id for b in first.blocks] == [b.chunk.id for b in second.blocks]


async def test_token_budget_is_respected(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    package = await _service(db_session).build(
        _request(doc.institution_id, query_for(chunks[0]), token_budget=300)
    )
    assert package.token_budget == 300
    assert package.blocks  # the top evidence is always kept


async def test_empty_input_yields_insufficient_package(db_session, admin_user) -> None:
    await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    package = await _service(db_session).build(_request(uuid.uuid4(), "anything"))
    assert package.sufficient is False
    assert package.blocks == []


async def test_fails_closed_when_no_evidence_is_governed(
    db_session, admin_user, monkeypatch
) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    service = _service(db_session)

    async def _none(*_a, **_k):
        return {}

    # Governance drops every candidate between retrieval and assembly.
    monkeypatch.setattr(service._assembly_repo, "load_governed", _none)  # noqa: SLF001
    with pytest.raises(EvidenceValidationError):
        await service.build(_request(doc.institution_id, query_for(chunks[0])))


async def test_superseded_evidence_never_reaches_the_package(db_session, admin_user) -> None:
    doc, v1, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    svc = _service(db_session)
    q = query_for(chunks[0])
    assert (await svc.build(_request(doc.institution_id, q))).blocks

    from tests.embedding_fixtures import make_chunk
    from tests.integration.helpers import make_version

    new_version = await make_version(db_session, actor_id=admin_user.id, document_id=doc.id)
    db_session.add(make_chunk(document=doc, version=new_version, index=0, embedded=True))
    await db_session.flush()
    await VersionService(db_session).replace_version(
        actor_id=admin_user.id, document_id=doc.id, version_id=new_version.id
    )

    package = await svc.build(_request(doc.institution_id, q))
    returned = {b.chunk.id for b in package.blocks}
    assert chunks[0].id not in returned
    assert chunks[1].id not in returned


# --- parent expansion (brief §3) --------------------------------------------


async def test_parent_expansion_adds_the_governed_parent(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    chunks[1].parent_chunk_id = chunks[0].id  # wire a real parent edge
    await db_session.flush()

    spec = GovernanceFilterService().resolve(
        RetrievalRequest(query="x", institution_id=doc.institution_id)
    )
    service = ParentExpansionService(AssemblyRepository(db_session))
    validated = [ValidatedEvidence(chunk=chunks[1], rerank_rank=1, cross_encoder_score=0.9)]
    added, decisions = await service.expand(
        validated, spec=spec, expansion_depth=1, max_parents=2, max_children=0
    )
    assert [e.chunk.id for e in added] == [chunks[0].id]
    assert added[0].origin.value == "expanded_parent"
    assert decisions


async def test_child_expansion_adds_the_governed_child(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    chunks[1].parent_chunk_id = chunks[0].id  # chunks[0] is the parent of chunks[1]
    await db_session.flush()

    spec = GovernanceFilterService().resolve(
        RetrievalRequest(query="x", institution_id=doc.institution_id)
    )
    service = ParentExpansionService(AssemblyRepository(db_session))
    validated = [ValidatedEvidence(chunk=chunks[0], rerank_rank=1, cross_encoder_score=0.9)]
    added, decisions = await service.expand(
        validated, spec=spec, expansion_depth=1, max_parents=0, max_children=3
    )
    assert chunks[1].id in {e.chunk.id for e in added}
    assert all(e.origin.value == "expanded_child" for e in added)
    assert decisions


async def test_expansion_disabled_adds_nothing(db_session, admin_user) -> None:
    doc, _v, chunks = await seed_indexed_document(db_session, actor_id=admin_user.id, texts=TEXTS)
    chunks[1].parent_chunk_id = chunks[0].id
    await db_session.flush()
    spec = GovernanceFilterService().resolve(
        RetrievalRequest(query="x", institution_id=doc.institution_id)
    )
    service = ParentExpansionService(AssemblyRepository(db_session))
    validated = [ValidatedEvidence(chunk=chunks[1], rerank_rank=1, cross_encoder_score=0.9)]
    added, _ = await service.expand(
        validated, spec=spec, expansion_depth=1, max_parents=0, max_children=0
    )
    assert added == []

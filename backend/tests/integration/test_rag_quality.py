"""Integration tests for Advanced RAG Quality features (Query Planner, Multi-step, Compression, Citation checking, Reflection)."""

from __future__ import annotations

import uuid
import pytest
from unittest.mock import MagicMock

from app.context.types import ContextPackage, EvidenceBlock, Citation, ContextRequest
from app.reranking.types import RerankRequest
from app.retrieval.types import RetrievalRequest
from app.core.config import get_settings
from app.models.enums import LifecycleStatus
from app.models.document_version import DocumentVersion
from app.services.retrieval_planner_service import RetrievalPlannerService, RetrievalIntent
from app.services.context_compression_service import ContextCompressionService
from app.services.citation_verification_service import CitationVerificationService
from app.services.chat_service import ChatService
from app.generation.types import ChatRequest
from tests.conftest import auth_headers
from tests.retrieval_fixtures import seed_indexed_document
from tests.embedding_fixtures import FakeEmbeddingProvider
from tests.generation_fixtures import FakeLLMProvider
from tests.reranking_fixtures import FakeCrossEncoderProvider

pytestmark = pytest.mark.asyncio


async def test_query_planner_routing() -> None:
    planner = RetrievalPlannerService()

    plan_admin = planner.plan("Get active model system status")
    assert plan_admin.intent == RetrievalIntent.ADMINISTRATIVE
    assert plan_admin.chunk_limit == 2
    assert plan_admin.use_multi_step is False

    plan_compare = planner.plan("Compare attendance rules for 2024 vs 2025")
    assert plan_compare.intent == RetrievalIntent.COMPARISON
    assert plan_compare.chunk_limit == 20
    assert plan_compare.use_multi_step is True

    plan_standard = planner.plan("What is the attendance threshold?")
    assert plan_standard.intent == RetrievalIntent.DEFINITION
    assert plan_standard.chunk_limit == 3


async def test_context_compression_pruning() -> None:
    # Build package with duplicate sentences
    block_a = EvidenceBlock(
        chunk=MagicMock(
            content="Students must maintain 75% attendance. This is a strict rule.", id=uuid.uuid4()
        ),
        citations=[
            Citation(
                chunk_id=str(uuid.uuid4()),
                document_id=str(uuid.uuid4()),
                document_version_id=str(uuid.uuid4()),
                section_path="",
                section_heading=None,
                heading_path=[],
                page_start=1,
                page_end=1,
            )
        ],
        role=MagicMock(),
        rerank_rank=1,
        cross_encoder_score=1.0,
        token_count=10,
    )
    block_b = EvidenceBlock(
        chunk=MagicMock(content="This is a strict rule. Medical leave is exempt.", id=uuid.uuid4()),
        citations=[
            Citation(
                chunk_id=str(uuid.uuid4()),
                document_id=str(uuid.uuid4()),
                document_version_id=str(uuid.uuid4()),
                section_path="",
                section_heading=None,
                heading_path=[],
                page_start=1,
                page_end=1,
            )
        ],
        role=MagicMock(),
        rerank_rank=2,
        cross_encoder_score=0.9,
        token_count=10,
    )
    package = ContextPackage(
        query="test",
        blocks=[block_a, block_b],
        token_count=20,
        token_budget=1000,
        confidence=1.0,
        sufficient=True,
        trace=[],
        timings=MagicMock(),
        rerank=MagicMock(),
    )

    compressed = ContextCompressionService().compress(package)
    assert len(compressed.blocks) == 2
    # Second block's redundant "This is a strict rule" sentence should be pruned
    assert "This is a strict rule." not in compressed.blocks[1].text
    assert "Medical leave is exempt." in compressed.blocks[1].text


async def test_citation_verification(db_session) -> None:
    # 1. Seed active document version
    version_id = uuid.uuid4()
    active_version = DocumentVersion(
        id=version_id,
        document_id=uuid.uuid4(),
        version_number=1,
        lifecycle_status=LifecycleStatus.ACTIVE,
        effective_date=pytest.importorskip("datetime").datetime.now(),
        file_path="policy.pdf",
        original_filename="policy.pdf",
        mime_type="application/pdf",
        checksum="a" * 64,
        file_size=100,
        uploaded_by=uuid.uuid4(),
    )
    db_session.add(active_version)
    await db_session.flush()

    block = EvidenceBlock(
        chunk=MagicMock(content="Students must maintain 75% attendance.", id=uuid.uuid4()),
        citations=[
            Citation(
                chunk_id=str(uuid.uuid4()),
                document_id=str(uuid.uuid4()),
                document_version_id=str(version_id),
                section_path="",
                section_heading=None,
                heading_path=[],
                page_start=1,
                page_end=1,
            )
        ],
        role=MagicMock(),
        rerank_rank=1,
        cross_encoder_score=1.0,
        token_count=10,
    )
    package = ContextPackage(
        query="test",
        blocks=[block],
        token_count=10,
        token_budget=1000,
        confidence=1.0,
        sufficient=True,
        trace=[],
        timings=MagicMock(),
        rerank=MagicMock(),
    )

    cite_verifier = CitationVerificationService(db_session)

    # Valid matching quote
    report_ok = await cite_verifier.verify_citations(
        'As stated: "maintain 75% attendance" [1]', package
    )
    assert report_ok.passed is True
    assert len(report_ok.errors) == 0

    # Fabricated mismatched quote
    report_fail = await cite_verifier.verify_citations(
        'As stated: "maintain 90% attendance" [1]', package
    )
    assert report_fail.passed is False
    assert any("not found in cited block" in err for err in report_fail.errors)


async def test_chat_service_reflection_loop_and_unknowns(session_factory, admin_user) -> None:
    # Seed active document
    async with session_factory() as session:
        doc, version, chunks = await seed_indexed_document(
            session,
            actor_id=admin_user.id,
            texts=["Students must maintain 75% attendance in every course."],
            institution_id=admin_user.institution_id,
        )
        await session.commit()
        doc_id, version_id = doc.id, version.id

    # 1. Fake LLM outputting supported content
    fake_llm = FakeLLMProvider()
    fake_llm.responses = [
        'The attendance rules state "maintain 75% attendance in every course" [1].'
    ]

    async with session_factory() as session:
        chat_svc = ChatService(
            session,
            settings=get_settings(),
            embedding_provider=FakeEmbeddingProvider(),
            reranker_provider=FakeCrossEncoderProvider(),
            llm_provider=fake_llm,
        )

        request = ChatRequest(
            context=ContextRequest(
                rerank=RerankRequest(
                    retrieval=RetrievalRequest(
                        query="attendance policy rules",
                        institution_id=admin_user.institution_id,
                    )
                ),
                token_budget=1000,
            ),
        )

        res = await chat_svc.answer(request)
        assert res.refused is False
        assert "75% attendance" in res.answer

    # 2. Fake LLM outputting unsupported/low-grounding content -> unknown classification
    fake_llm_low = FakeLLMProvider(mode="ungrounded")

    async with session_factory() as session:
        chat_svc_low = ChatService(
            session,
            settings=get_settings(),
            embedding_provider=FakeEmbeddingProvider(),
            reranker_provider=FakeCrossEncoderProvider(),
            llm_provider=fake_llm_low,
        )

        res_low = await chat_svc_low.answer(request)
        # Low grounding score should result in a refusal
        assert res_low.refused is True

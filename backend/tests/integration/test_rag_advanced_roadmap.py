"""Integration tests for the RAG Roadmap upgrades (Retrieval Planning, Graph Expansion, Temporal Validity, Adaptive Budgets, Coverage, and Contradictions)."""

from __future__ import annotations

import datetime
import uuid
import pytest
from unittest.mock import MagicMock

from app.context.types import ContextRequest, ContextPackage, EvidenceBlock, Citation
from app.reranking.types import RerankRequest
from app.retrieval.types import RetrievalRequest, RetrievalCandidate
from app.core.config import get_settings
from app.models.enums import LifecycleStatus
from app.models.document_version import DocumentVersion
from app.models.document import Document
from app.models.enums import SourceType
from app.services.retrieval_planner_service import RetrievalPlannerService, RetrievalIntent
from app.services.contradiction_detector_service import ContradictionDetectorService
from app.services.evidence_coverage_service import EvidenceCoverageService
from app.services.evidence_graph_service import EvidenceGraphService
from app.services.chat_service import ChatService
from app.generation.types import ChatRequest
from tests.conftest import auth_headers
from tests.retrieval_fixtures import seed_indexed_document
from tests.embedding_fixtures import FakeEmbeddingProvider
from tests.generation_fixtures import FakeLLMProvider
from tests.reranking_fixtures import FakeCrossEncoderProvider

pytestmark = pytest.mark.asyncio


async def test_retrieval_planning_and_temporal_filtering(session_factory, admin_user) -> None:
    # 1. Seed two document versions (2024 vs 2025)
    async with session_factory() as session:
        # Create separate documents to avoid one-active-version constraint
        doc_2024 = Document(
            id=uuid.uuid4(),
            title="Attendance Rules 2024",
            source_type=SourceType.POLICY,
            priority_tier=2,
            institution_id=admin_user.institution_id,
            language="en",
            created_by=admin_user.id,
        )
        doc_2025 = Document(
            id=uuid.uuid4(),
            title="Attendance Rules 2025",
            source_type=SourceType.POLICY,
            priority_tier=2,
            institution_id=admin_user.institution_id,
            language="en",
            created_by=admin_user.id,
        )
        session.add(doc_2024)
        session.add(doc_2025)
        await session.flush()

        v_2024 = DocumentVersion(
            id=uuid.uuid4(),
            document_id=doc_2024.id,
            version_number=1,
            lifecycle_status=LifecycleStatus.ACTIVE,
            effective_date=datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc),
            file_path="policy_2024.pdf",
            original_filename="policy_2024.pdf",
            mime_type="application/pdf",
            checksum="a" * 64,
            file_size=100,
            uploaded_by=admin_user.id,
        )
        v_2025 = DocumentVersion(
            id=uuid.uuid4(),
            document_id=doc_2025.id,
            version_number=1,
            lifecycle_status=LifecycleStatus.ACTIVE,
            effective_date=datetime.datetime(2025, 1, 1, tzinfo=datetime.timezone.utc),
            file_path="policy_2025.pdf",
            original_filename="policy_2025.pdf",
            mime_type="application/pdf",
            checksum="b" * 64,
            file_size=100,
            uploaded_by=admin_user.id,
        )
        session.add(v_2024)
        session.add(v_2025)
        await session.commit()

    # Verify query planning extracts the temporal date
    planner = RetrievalPlannerService()
    plan_2024 = planner.plan("Show attendance rules for 2024 timeline")
    assert plan_2024.intent == RetrievalIntent.TIMELINE
    assert "2024" in plan_2024.temporal_range


async def test_contradiction_detector_finds_conflict() -> None:
    # Build package with two conflicting attendance percentage rules
    block_a = EvidenceBlock(
        chunk=MagicMock(content="Students must maintain 75% attendance.", id=uuid.uuid4()),
        citations=[
            Citation(
                chunk_id=str(uuid.uuid4()),
                document_id=str(uuid.uuid4()),
                document_version_id=str(uuid.uuid4()),
                section_path="sec_a",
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
        chunk=MagicMock(content="Students must maintain 80% attendance.", id=uuid.uuid4()),
        citations=[
            Citation(
                chunk_id=str(uuid.uuid4()),
                document_id=str(uuid.uuid4()),
                document_version_id=str(uuid.uuid4()),
                section_path="sec_b",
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
        query="attendance percentage conflict",
        blocks=[block_a, block_b],
        token_count=20,
        token_budget=1000,
        confidence=1.0,
        sufficient=True,
        trace=[],
        timings=MagicMock(),
        rerank=MagicMock(),
    )

    detector = ContradictionDetectorService()
    report = detector.detect_contradictions(package)
    assert report.detected is True
    assert (
        report.message == "Conflicting information exists in the current university knowledge base."
    )
    assert report.conflicting_blocks == [1, 2]


async def test_evidence_coverage_scorer() -> None:
    # Build package
    block = EvidenceBlock(
        chunk=MagicMock(content="Students must maintain 75% attendance.", id=uuid.uuid4()),
        citations=[
            Citation(
                chunk_id=str(uuid.uuid4()),
                document_id=str(uuid.uuid4()),
                document_version_id=str(uuid.uuid4()),
                section_path="sec_a",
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
        query="gpa exam grades refund",
        blocks=[block],
        token_count=10,
        token_budget=1000,
        confidence=1.0,
        sufficient=True,
        trace=[],
        timings=MagicMock(),
        rerank=MagicMock(),
    )

    coverage_svc = EvidenceCoverageService()
    # Query words "gpa", "exam", "grades", "refund" have 0% overlap with "attendance", so coverage should fail
    report = coverage_svc.compute_coverage("gpa exam grades refund", package)
    assert report.passed is False
    assert report.score < 0.4


async def test_chat_service_contradiction_refusal(session_factory, admin_user) -> None:
    # Seed doc A with 75% attendance text
    async with session_factory() as session:
        await seed_indexed_document(
            session,
            actor_id=admin_user.id,
            texts=["Policy A says attendance is 75% for classes."],
            institution_id=admin_user.institution_id,
            source_type=SourceType.POLICY,
        )
        # Seed doc B with 80% attendance text
        await seed_indexed_document(
            session,
            actor_id=admin_user.id,
            texts=["Policy B says attendance is 80% for classes."],
            institution_id=admin_user.institution_id,
            source_type=SourceType.POLICY,
        )
        await session.commit()

    # Now query attendance rules and assert contradiction detection
    async with session_factory() as session:
        chat_svc = ChatService(
            session,
            settings=get_settings(),
            embedding_provider=FakeEmbeddingProvider(),
            reranker_provider=FakeCrossEncoderProvider(),
            llm_provider=FakeLLMProvider(),
        )

        request = ChatRequest(
            context=ContextRequest(
                rerank=RerankRequest(
                    retrieval=RetrievalRequest(
                        query="attendance rules",
                        institution_id=admin_user.institution_id,
                    )
                ),
                token_budget=1000,
            ),
        )

        res = await chat_svc.answer(request)
        assert res.refused is True
        assert (
            res.answer == "Conflicting information exists in the current university knowledge base."
        )
        assert res.fallback_reason == "contradictory_policies"
        assert len(res.citations) == 2


async def test_temporal_retrieval_retrieves_superseded_version(session_factory, admin_user) -> None:
    from app.services.version_service import VersionService
    from app.services.inputs import VersionCreateInput
    from app.services.hybrid_retrieval_service import HybridRetrievalService
    from app.retrieval.types import RetrievalRequest
    from tests.embedding_fixtures import make_chunk
    from datetime import UTC, datetime

    # Seed 2024 active version
    async with session_factory() as session:
        doc, v_2024, chunks = await seed_indexed_document(
            session,
            actor_id=admin_user.id,
            texts=["Old policy text 2024"],
            institution_id=admin_user.institution_id,
            effective_date=datetime(2024, 1, 1, tzinfo=UTC),
        )
        await session.commit()

    # Now create and replace with a 2025 version
    async with session_factory() as session:
        version_service = VersionService(session)
        # Create draft 2025 version
        v_2025 = await version_service.create_version(
            actor_id=admin_user.id,
            document_id=doc.id,
            data=VersionCreateInput(
                effective_date=datetime(2025, 1, 1, tzinfo=UTC),
                file_path="policy_2025.pdf",
                original_filename="policy_2025.pdf",
                mime_type="application/pdf",
                checksum="c" * 64,
                file_size=100,
            )
        )
        
        # Add a chunk to the 2025 version using make_chunk
        c_2025 = make_chunk(
            document=doc,
            version=v_2025,
            index=0,
            content="New policy text 2025",
            embedded=True,
        )
        session.add(c_2025)
        await session.flush()

        # Publish/replace v_2025
        await version_service.replace_version(
            actor_id=admin_user.id,
            document_id=doc.id,
            version_id=v_2025.id,
        )
        await session.commit()

    # Query as of 2024-06-01: should retrieve 2024 version
    async with session_factory() as session:
        retrieval_svc = HybridRetrievalService(
            session,
            settings=get_settings(),
            provider=FakeEmbeddingProvider(),
        )
        
        # 1. Retrieve as of 2024 (should get 2024 version)
        req_2024 = RetrievalRequest(
            query="policy text",
            institution_id=admin_user.institution_id,
            as_of=datetime(2024, 6, 1, tzinfo=UTC),
        )
        res_2024 = await retrieval_svc.retrieve(req_2024)
        assert len(res_2024.candidates) == 1
        assert res_2024.candidates[0].chunk.content == "Old policy text 2024"

        # 2. Retrieve as of 2025 (should get 2025 version)
        req_2025 = RetrievalRequest(
            query="policy text",
            institution_id=admin_user.institution_id,
            as_of=datetime(2025, 6, 1, tzinfo=UTC),
        )
        res_2025 = await retrieval_svc.retrieve(req_2025)
        assert len(res_2025.candidates) == 1
        assert res_2025.candidates[0].chunk.content == "New policy text 2025"


async def test_confidence_model_scoring() -> None:
    from app.services.confidence_model_service import RetrievalConfidenceModel
    from app.services.retrieval_planner_service import RetrievalPlannerService
    from app.context.types import ContextPackage, EvidenceBlock, Citation
    from app.generation.types import GroundingReport

    planner = RetrievalPlannerService()
    plan = planner.plan("Show attendance rules")

    # Set up mock objects
    block = MagicMock()
    block.cross_encoder_score = 0.8
    block.citations = [MagicMock()]
    
    package = MagicMock()
    package.confidence = 0.9
    package.citation_coverage = 1.0
    package.blocks = [block]

    grounding = MagicMock()
    grounding.grounding_score = 0.85

    model = RetrievalConfidenceModel(plan)
    score = model.compute_composite_confidence(package, grounding)

    # Weights: w_retrieval=0.15, w_reranker=0.25, w_citation=0.15, w_grounding=0.25, w_planner=0.20
    # retrieval_conf = 0.9 -> 0.135
    # reranker_conf = (0.8 + 1)/2 = 0.9 -> 0.225
    # citation_conf = 1.0 -> 0.15
    # grounding_conf = 0.85 -> 0.2125
    # planner_conf = 0.8 -> 0.16
    # Total = 0.135 + 0.225 + 0.15 + 0.2125 + 0.16 = 0.8825 -> rounded to 0.883
    assert score == 0.883

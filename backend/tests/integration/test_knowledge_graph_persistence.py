"""Integration tests for persisted Knowledge Graph, Policy Timeline Engine, and Diagnostics."""

from __future__ import annotations

import datetime
import uuid
import pytest
from unittest.mock import MagicMock

from app.models.relationship import KnowledgeGraphEdge
from app.models.enums import LifecycleStatus, SourceType, ChunkType
from app.models.document_version import DocumentVersion
from app.models.document import Document
from app.models.chunk import Chunk
from app.services.graph_populator_service import GraphPopulatorService
from app.services.evidence_graph_service import EvidenceGraphService
from app.services.timeline_engine_service import PolicyTimelineEngine
from app.services.chat_service import ChatService
from app.context.types import ContextPackage, EvidenceBlock, Citation
from app.generation.types import GroundedResponse
from tests.embedding_fixtures import FakeEmbeddingProvider
from tests.generation_fixtures import FakeLLMProvider
from tests.reranking_fixtures import FakeCrossEncoderProvider

pytestmark = pytest.mark.asyncio


async def test_persisted_relationship_model(session_factory) -> None:
    async with session_factory() as session:
        # Create relation edge
        edge = KnowledgeGraphEdge(
            relationship_type="HAS_EXCEPTION",
            source_node_type="chunk",
            source_node_id=uuid.uuid4(),
            target_node_type="chunk",
            target_node_id=uuid.uuid4(),
            metadata_json={"details": "test relation"}
        )
        session.add(edge)
        await session.commit()

        # Query it back
        stmt = select(KnowledgeGraphEdge).where(KnowledgeGraphEdge.relationship_type == "HAS_EXCEPTION")
        res = await session.execute(stmt)
        edges = res.scalars().all()
        assert len(edges) == 1
        assert edges[0].metadata_json == {"details": "test relation"}


async def test_graph_populator_and_persisted_evidence_graph_expansion(session_factory, admin_user) -> None:
    async with session_factory() as session:
        # Seed a policy document with rule and exception
        doc = Document(
            id=uuid.uuid4(),
            title="Grading Policy",
            source_type=SourceType.POLICY,
            priority_tier=2,
            institution_id=admin_user.institution_id,
            language="en",
            created_by=admin_user.id,
        )
        session.add(doc)
        await session.flush()

        v = DocumentVersion(
            id=uuid.uuid4(),
            document_id=doc.id,
            version_number=1,
            lifecycle_status=LifecycleStatus.ACTIVE,
            effective_date=datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc),
            file_path="grading.pdf",
            original_filename="grading.pdf",
            mime_type="application/pdf",
            checksum="b" * 64,
            file_size=120,
            uploaded_by=admin_user.id,
        )
        session.add(v)
        await session.flush()

        # Seed rule chunk
        rule = Chunk(
            id=uuid.uuid4(),
            document_id=doc.id,
            document_version_id=v.id,
            chunk_index=0,
            section_path="2.1",
            section_heading="Grading",
            chunk_type=ChunkType.RULE,
            content="Pass grade is 50% minimum.",
            char_count=26,
            token_estimate=6,
            start_element=0,
            end_element=0,
            institution_id=admin_user.institution_id,
            language="en",
            source_priority=2,
            effective_date=datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc),
            lifecycle_status_at_ingest=LifecycleStatus.ACTIVE,
            content_hash="r" * 64,
        )
        session.add(rule)

        # Seed exception chunk
        exc = Chunk(
            id=uuid.uuid4(),
            document_id=doc.id,
            document_version_id=v.id,
            chunk_index=1,
            section_path="2.1",
            section_heading="Grading Exceptions",
            chunk_type=ChunkType.EXCEPTION,
            content="Waivers for medical circumstances are allowed.",
            char_count=45,
            token_estimate=9,
            start_element=1,
            end_element=1,
            institution_id=admin_user.institution_id,
            language="en",
            source_priority=2,
            effective_date=datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc),
            lifecycle_status_at_ingest=LifecycleStatus.ACTIVE,
            content_hash="x" * 64,
        )
        session.add(exc)
        await session.commit()

        # 1. Run GraphPopulatorService
        populator = GraphPopulatorService(session)
        await populator.populate_version_nodes(v.id)

        # Verify HAS_VERSION and HAS_EXCEPTION edges are persisted
        stmt_edges = select(KnowledgeGraphEdge).where(
            KnowledgeGraphEdge.relationship_type.in_(["HAS_VERSION", "HAS_EXCEPTION"])
        )
        res_edges = await session.execute(stmt_edges)
        edges = res_edges.scalars().all()
        assert len(edges) == 2
        relationship_types = {e.relationship_type for e in edges}
        assert "HAS_VERSION" in relationship_types
        assert "HAS_EXCEPTION" in relationship_types

        # 2. Run EvidenceGraphService (which traverses the persisted edges)
        graph_svc = EvidenceGraphService(session)
        
        from app.retrieval.types import RetrievalCandidate
        cand = RetrievalCandidate(
            chunk=rule,
            rrf_score=0.8,
            final_rank=1,
            dense_rank=1,
            dense_score=0.8,
            sparse_rank=1,
            sparse_score=0.8,
            governance=v,
        )
        expanded = await graph_svc.expand_candidates([cand], limit=5)
        # Should pull the exception chunk because of the HAS_EXCEPTION edge
        assert len(expanded) == 2
        assert expanded[1].chunk.id == exc.id
        assert expanded[1].reason == "graph_persisted_chunk"


async def test_policy_timeline_engine(session_factory, admin_user) -> None:
    async with session_factory() as session:
        # Seed a policy document
        doc = Document(
            id=uuid.uuid4(),
            title="Attendance Rules",
            source_type=SourceType.POLICY,
            priority_tier=2,
            institution_id=admin_user.institution_id,
            language="en",
            created_by=admin_user.id,
        )
        session.add(doc)
        await session.flush()

        # Seed 2023 version
        v_2023 = DocumentVersion(
            id=uuid.uuid4(),
            document_id=doc.id,
            version_number=1,
            lifecycle_status=LifecycleStatus.SUPERSEDED,
            effective_date=datetime.datetime(2023, 1, 1, tzinfo=datetime.timezone.utc),
            file_path="attendance_2023.pdf",
            original_filename="attendance_2023.pdf",
            mime_type="application/pdf",
            checksum="1" * 64,
            file_size=100,
            uploaded_by=admin_user.id,
        )
        session.add(v_2023)
        
        # Seed 2024 version
        v_2024 = DocumentVersion(
            id=uuid.uuid4(),
            document_id=doc.id,
            version_number=2,
            lifecycle_status=LifecycleStatus.ACTIVE,
            effective_date=datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc),
            file_path="attendance_2024.pdf",
            original_filename="attendance_2024.pdf",
            mime_type="application/pdf",
            checksum="2" * 64,
            file_size=100,
            uploaded_by=admin_user.id,
        )
        session.add(v_2024)
        await session.flush()

        # Seed chunks
        c_2023 = Chunk(
            id=uuid.uuid4(),
            document_id=doc.id,
            document_version_id=v_2023.id,
            chunk_index=0,
            section_path="1.0",
            section_heading="Rules",
            chunk_type=ChunkType.RULE,
            content="70% attendance required in 2023.",
            char_count=32,
            token_estimate=8,
            start_element=0,
            end_element=0,
            institution_id=admin_user.institution_id,
            language="en",
            source_priority=2,
            effective_date=datetime.datetime(2023, 1, 1, tzinfo=datetime.timezone.utc),
            lifecycle_status_at_ingest=LifecycleStatus.SUPERSEDED,
            content_hash="3" * 64,
        )
        session.add(c_2023)

        c_2024 = Chunk(
            id=uuid.uuid4(),
            document_id=doc.id,
            document_version_id=v_2024.id,
            chunk_index=0,
            section_path="1.0",
            section_heading="Rules",
            chunk_type=ChunkType.RULE,
            content="75% attendance required in 2024.",
            char_count=32,
            token_estimate=8,
            start_element=0,
            end_element=0,
            institution_id=admin_user.institution_id,
            language="en",
            source_priority=2,
            effective_date=datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc),
            lifecycle_status_at_ingest=LifecycleStatus.ACTIVE,
            content_hash="4" * 64,
        )
        session.add(c_2024)
        await session.commit()

        # Run PolicyTimelineEngine
        engine = PolicyTimelineEngine(session)
        timeline = await engine.get_policy_timeline(doc.id, section_path="1.0")

        assert len(timeline) == 2
        # Order by effective date: 2023 first, then 2024
        assert timeline[0]["version_number"] == 1
        assert timeline[0]["chunks"][0]["content"] == "70% attendance required in 2023."
        
        assert timeline[1]["version_number"] == 2
        assert timeline[1]["chunks"][0]["content"] == "75% attendance required in 2024."


async def test_retrieval_diagnostics_payload() -> None:
    # Build package mock
    chunk = MagicMock()
    chunk.id = uuid.uuid4()
    chunk.section_path = "1.0"
    
    cand = MagicMock()
    cand.chunk = chunk
    cand.reason = "graph_persisted_chunk"
    
    retrieval = MagicMock()
    retrieval.candidates = [cand]
    
    from app.services.retrieval_planner_service import RetrievalPlan
    from app.services.entity_extractor_service import ExtractedEntities
    plan = RetrievalPlan(
        intent="timeline",
        chunk_limit=5,
        use_multi_step=True,
        entities=ExtractedEntities(department="Registrar")
    )
    retrieval.query_plan = plan
    
    rerank = MagicMock()
    rerank.retrieval = retrieval
    
    block = MagicMock()
    block.text = "chunk text snippet"
    block.chunk = chunk
    block.cross_encoder_score = 0.95
    
    package = ContextPackage(
        query="test query",
        blocks=[block],
        token_count=10,
        token_budget=1000,
        confidence=1.0,
        sufficient=True,
        trace=[],
        timings=MagicMock(),
        rerank=rerank,
    )
    
    # Run _build_diagnostics logic mock
    chat_svc = MagicMock()
    # We call the actual method directly using the class definition since it's a stateless helper
    from app.services.chat_service import ChatService
    diagnostics = ChatService._build_diagnostics(chat_svc, package)
    
    assert diagnostics["planner"]["intent"] == "timeline"
    assert diagnostics["entities"]["department"] == "Registrar"
    assert diagnostics["graph_expansion_count"] == 1
    assert diagnostics["final_context_blocks"][0]["score"] == 0.95


from sqlalchemy import select

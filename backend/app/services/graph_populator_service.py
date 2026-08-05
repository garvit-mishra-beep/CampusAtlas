from __future__ import annotations

import uuid
from typing import Any
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.relationship import KnowledgeGraphEdge
from app.models.chunk import Chunk
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.enums import ChunkType, LifecycleStatus, SourceType

class GraphPopulatorService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def populate_version_nodes(self, version_id: uuid.UUID) -> None:
        # 1. Clean existing edges for this version to prevent duplicates
        stmt_del = delete(KnowledgeGraphEdge).where(
            ((KnowledgeGraphEdge.source_node_type == "version") & (KnowledgeGraphEdge.source_node_id == version_id)) |
            ((KnowledgeGraphEdge.target_node_type == "version") & (KnowledgeGraphEdge.target_node_id == version_id)) |
            ((KnowledgeGraphEdge.source_node_type == "chunk") & (KnowledgeGraphEdge.source_node_id.in_(
                select(Chunk.id).where(Chunk.document_version_id == version_id)
            )))
        )
        await self._session.execute(stmt_del)

        # Retrieve document and version details
        stmt_v = select(DocumentVersion).where(DocumentVersion.id == version_id)
        res_v = await self._session.execute(stmt_v)
        version = res_v.scalars().first()
        if not version:
            return

        stmt_d = select(Document).where(Document.id == version.document_id)
        res_d = await self._session.execute(stmt_d)
        doc = res_d.scalars().first()
        if not doc:
            return

        # 2. Add HAS_VERSION edge (Document -> DocumentVersion)
        edge_hv = KnowledgeGraphEdge(
            relationship_type="HAS_VERSION",
            source_node_type="document",
            source_node_id=doc.id,
            target_node_type="version",
            target_node_id=version.id,
            metadata_json={"document_title": doc.title, "version_number": version.version_number}
        )
        self._session.add(edge_hv)

        # Retrieve all chunks for this version
        stmt_chunks = select(Chunk).where(Chunk.document_version_id == version_id)
        res_chunks = await self._session.execute(stmt_chunks)
        chunks = res_chunks.scalars().all()

        # Build chunks by section path for exception mapping
        chunks_by_sec = {}
        for c in chunks:
            chunks_by_sec.setdefault(c.section_path, []).append(c)

        for c in chunks:
            # 3. Add HAS_EXCEPTION edges (Chunk (RULE) -> Chunk (EXCEPTION))
            if c.chunk_type == ChunkType.RULE:
                sec_chunks = chunks_by_sec.get(c.section_path, [])
                for sc in sec_chunks:
                    if sc.chunk_type == ChunkType.EXCEPTION:
                        edge_exc = KnowledgeGraphEdge(
                            relationship_type="HAS_EXCEPTION",
                            source_node_type="chunk",
                            source_node_id=c.id,
                            target_node_type="chunk",
                            target_node_id=sc.id,
                        )
                        self._session.add(edge_exc)

            # 4. Add REFERS_TO edges (Chunk -> Section Path / Chunk)
            if c.references_section:
                for ref_sec in c.references_section:
                    # Find if there's any active chunk matching the referenced section
                    stmt_target_chunk = select(Chunk).join(DocumentVersion, Chunk.document_version_id == DocumentVersion.id).where(
                        DocumentVersion.lifecycle_status == LifecycleStatus.ACTIVE,
                        Chunk.section_path == ref_sec
                    ).limit(1)
                    res_tc = await self._session.execute(stmt_target_chunk)
                    tc = res_tc.scalars().first()
                    
                    edge_ref = KnowledgeGraphEdge(
                        relationship_type="REFERS_TO",
                        source_node_type="chunk",
                        source_node_id=c.id,
                        target_node_type="chunk" if tc else "section_path",
                        target_node_id=tc.id if tc else uuid.uuid4(),  # placeholder if not resolved yet
                        metadata_json={"section_path": ref_sec}
                    )
                    self._session.add(edge_ref)

            # 5. Add SAME_DEPARTMENT edges (Chunk -> Chunk / Document)
            if doc.department or c.department:
                dept = doc.department or c.department
                edge_dept = KnowledgeGraphEdge(
                    relationship_type="SAME_DEPARTMENT",
                    source_node_type="chunk",
                    source_node_id=c.id,
                    target_node_type="document",
                    target_node_id=doc.id,
                    metadata_json={"department": dept}
                )
                self._session.add(edge_dept)

        # 6. Add AMENDS edges (DocumentVersion -> DocumentVersion)
        if doc.source_type in [SourceType.CIRCULAR, SourceType.NOTICE]:
            target_versions = set()
            for c in chunks:
                if c.references_section:
                    for ref_sec in c.references_section:
                        stmt_target = select(Chunk.document_version_id).join(DocumentVersion, Chunk.document_version_id == DocumentVersion.id).where(
                            DocumentVersion.lifecycle_status == LifecycleStatus.ACTIVE,
                            Chunk.section_path == ref_sec
                        ).limit(1)
                        res_target = await self._session.execute(stmt_target)
                        target_v_id = res_target.scalars().first()
                        if target_v_id:
                            target_versions.add(target_v_id)
            
            for tv_id in target_versions:
                edge_amend = KnowledgeGraphEdge(
                    relationship_type="AMENDS",
                    source_node_type="version",
                    source_node_id=version.id,
                    target_node_type="version",
                    target_node_id=tv_id,
                )
                self._session.add(edge_amend)

        await self._session.flush()

    async def populate_lifecycle_edges(
        self, source_version_id: uuid.UUID, target_version_id: uuid.UUID, relationship_type: str
    ) -> None:
        """Create version-to-version edges like SUPERSEDES or AMENDS."""
        edge = KnowledgeGraphEdge(
            relationship_type=relationship_type,
            source_node_type="version",
            source_node_id=source_version_id,
            target_node_type="version",
            target_node_id=target_version_id,
        )
        self._session.add(edge)
        await self._session.flush()

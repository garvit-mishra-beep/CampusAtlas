from __future__ import annotations

from typing import Any
from sqlalchemy import select
from app.models.chunk import Chunk
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.enums import ChunkType, LifecycleStatus, SourceType
from app.retrieval.types import RetrievalCandidate

class RetrievalAnalyzerService:
    def __init__(self, session: Any) -> None:
        self._session = session

    async def analyze_and_retrieve_missing(
        self,
        candidates: list[RetrievalCandidate],
        query: str,
        institution_id: Any,
        as_of: Any,
    ) -> list[RetrievalCandidate]:
        if not candidates:
            return candidates

        existing_section_paths = {c.chunk.section_path for c in candidates}
        existing_doc_ids = {c.chunk.document_id for c in candidates}
        existing_doc_types = set()
        
        doc_ids_list = list(existing_doc_ids)
        if doc_ids_list:
            stmt_types = select(Document.id, Document.source_type).where(Document.id.in_(doc_ids_list))
            res_types = await self._session.execute(stmt_types)
            for doc_id, src_type in res_types.all():
                existing_doc_types.add(src_type)

        missing_candidates = []
        seen_ids = {str(c.chunk.id) for c in candidates}

        for cand in list(candidates):
            chunk = cand.chunk

            # 1. Unresolved exceptions
            rule_text = chunk.content.lower()
            has_exception_ref = any(k in rule_text for k in ["except", "unless", "excluding", "subject to"])
            
            has_exception_chunk = any(
                c.chunk.document_version_id == chunk.document_version_id and c.chunk.chunk_type == ChunkType.EXCEPTION
                for c in candidates
            )
            
            if has_exception_ref and not has_exception_chunk:
                stmt = select(Chunk).where(
                    Chunk.document_version_id == chunk.document_version_id,
                    Chunk.chunk_type == ChunkType.EXCEPTION
                ).limit(2)
                res = await self._session.execute(stmt)
                for exc_chunk in res.scalars().all():
                    if str(exc_chunk.id) not in seen_ids:
                        seen_ids.add(str(exc_chunk.id))
                        missing_candidates.append(
                            RetrievalCandidate(
                                chunk=exc_chunk,
                                rrf_score=cand.rrf_score * 0.9,
                                final_rank=cand.final_rank + 1,
                                dense_rank=cand.dense_rank,
                                dense_score=cand.dense_score,
                                sparse_rank=cand.sparse_rank,
                                sparse_score=cand.sparse_score,
                                governance=cand.governance,
                                reason="analyzer_unresolved_exception",
                            )
                        )

            # 2. Unresolved references
            if chunk.references_section:
                for ref_sec in chunk.references_section:
                    if ref_sec not in existing_section_paths:
                        stmt = select(Chunk).join(DocumentVersion, Chunk.document_version_id == DocumentVersion.id).where(
                            Chunk.institution_id == institution_id,
                            DocumentVersion.lifecycle_status == LifecycleStatus.ACTIVE,
                            Chunk.section_path == ref_sec
                        ).limit(2)
                        res = await self._session.execute(stmt)
                        for ref_chunk in res.scalars().all():
                            if str(ref_chunk.id) not in seen_ids:
                                seen_ids.add(str(ref_chunk.id))
                                missing_candidates.append(
                                    RetrievalCandidate(
                                        chunk=ref_chunk,
                                        rrf_score=cand.rrf_score * 0.85,
                                        final_rank=cand.final_rank + 2,
                                        dense_rank=cand.dense_rank,
                                        dense_score=cand.dense_score,
                                        sparse_rank=cand.sparse_rank,
                                        sparse_score=cand.sparse_score,
                                        governance=cand.governance,
                                        reason="analyzer_unresolved_reference",
                                    )
                                )

            # 3. Missing circulars/amendments
            is_reg_or_pol = any(t in existing_doc_types for t in [SourceType.REGULATION, SourceType.POLICY])
            has_circular_or_notice = any(t in existing_doc_types for t in [SourceType.CIRCULAR, SourceType.NOTICE])
            
            if is_reg_or_pol and not has_circular_or_notice:
                stmt = select(Chunk).join(Document, Chunk.document_id == Document.id).join(
                    DocumentVersion, Chunk.document_version_id == DocumentVersion.id
                ).where(
                    Chunk.institution_id == institution_id,
                    DocumentVersion.lifecycle_status == LifecycleStatus.ACTIVE,
                    Document.source_type.in_([SourceType.CIRCULAR, SourceType.NOTICE]),
                    Chunk.references_section.like(f'%"{chunk.section_path}"%')
                ).limit(2)
                res = await self._session.execute(stmt)
                for amend_chunk in res.scalars().all():
                    if str(amend_chunk.id) not in seen_ids:
                        seen_ids.add(str(amend_chunk.id))
                        missing_candidates.append(
                            RetrievalCandidate(
                                chunk=amend_chunk,
                                rrf_score=cand.rrf_score * 0.8,
                                final_rank=cand.final_rank + 3,
                                dense_rank=cand.dense_rank,
                                dense_score=cand.dense_score,
                                sparse_rank=cand.sparse_rank,
                                sparse_score=cand.sparse_score,
                                governance=cand.governance,
                                reason="analyzer_missing_amendment",
                            )
                        )

        return candidates + missing_candidates

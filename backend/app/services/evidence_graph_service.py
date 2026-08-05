"""EvidenceGraphService — graph-aware expansion of retrieved chunk nodes using persisted structural relations."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select

from app.models.chunk import Chunk
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.enums import ChunkType, LifecycleStatus, SourceType
from app.models.relationship import KnowledgeGraphEdge


class EvidenceGraphService:
    def __init__(self, session: Any) -> None:
        self._session = session

    async def expand_candidates(self, candidates: list[Any], limit: int = 15) -> list[Any]:
        if not candidates:
            return candidates

        expanded_candidates = list(candidates)
        seen_chunk_ids = {str(c.chunk.id) for c in candidates}

        # BFS queue storing tuples of (candidate, traversal_depth)
        queue = [(cand, 0) for cand in candidates]
        max_depth = 2

        while queue and len(expanded_candidates) < limit:
            curr_cand, depth = queue.pop(0)
            if depth >= max_depth:
                continue

            chunk = curr_cand.chunk
            related_chunk_ids = []

            # Query persisted relationships
            stmt = select(KnowledgeGraphEdge).where(
                (KnowledgeGraphEdge.source_node_id == chunk.id) |
                (KnowledgeGraphEdge.source_node_id == chunk.document_version_id)
            )
            res = await self._session.execute(stmt)
            edges = res.scalars().all()

            for edge in edges:
                if edge.target_node_type == "chunk":
                    related_chunk_ids.append(edge.target_node_id)
                elif edge.target_node_type == "version":
                    # For related versions, fetch active chunks from that version matching the same section_path
                    stmt_v_chunks = select(Chunk).where(
                        Chunk.document_version_id == edge.target_node_id,
                        Chunk.section_path == chunk.section_path
                    ).limit(2)
                    res_vc = await self._session.execute(stmt_v_chunks)
                    for vc in res_vc.scalars().all():
                        vc_id = str(vc.id)
                        if vc_id not in seen_chunk_ids:
                            seen_chunk_ids.add(vc_id)
                            
                            from app.retrieval.types import RetrievalCandidate
                            cloned = RetrievalCandidate(
                                chunk=vc,
                                rrf_score=curr_cand.rrf_score * 0.7,
                                final_rank=curr_cand.final_rank + 5,
                                dense_rank=curr_cand.dense_rank,
                                dense_score=curr_cand.dense_score,
                                sparse_rank=curr_cand.sparse_rank,
                                sparse_score=curr_cand.sparse_score,
                                governance=curr_cand.governance,
                                reason="graph_persisted_version",
                            )
                            expanded_candidates.append(cloned)
                            queue.append((cloned, depth + 1))

            if related_chunk_ids:
                # Deduplicate and query
                unique_ids = [rid for rid in related_chunk_ids if str(rid) not in seen_chunk_ids]
                if unique_ids:
                    stmt_related = select(Chunk).where(Chunk.id.in_(unique_ids))
                    res_rel = await self._session.execute(stmt_related)
                    for rc in res_rel.scalars().all():
                        rcid = str(rc.id)
                        if rcid not in seen_chunk_ids:
                            seen_chunk_ids.add(rcid)
                            
                            from app.retrieval.types import RetrievalCandidate
                            cloned = RetrievalCandidate(
                                chunk=rc,
                                rrf_score=curr_cand.rrf_score * 0.7,
                                final_rank=curr_cand.final_rank + 5,
                                dense_rank=curr_cand.dense_rank,
                                dense_score=curr_cand.dense_score,
                                sparse_rank=curr_cand.sparse_rank,
                                sparse_score=curr_cand.sparse_score,
                                governance=curr_cand.governance,
                                reason="graph_persisted_chunk",
                            )
                            expanded_candidates.append(cloned)
                            queue.append((cloned, depth + 1))

            if len(expanded_candidates) >= limit:
                break

        return expanded_candidates[:limit]

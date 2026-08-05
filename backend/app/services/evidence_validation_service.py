"""EvidenceValidationService — reject invalid evidence (brief §2, §16).

The first assembly gate. For each reranked candidate it re-checks, against freshly
loaded live state, that the evidence is still servable:

* **Governance still valid / active** — the chunk is in the governed set
  (`AssemblyRepository.load_governed`); a candidate that lost governance is dropped.
* **Citation metadata intact** — document, version, and section identifiers present.
* **Chunk integrity** — non-empty content.

Survivors carry the **freshly loaded** governed chunk, so assembly demonstrably
never operates on stale evidence (rule #5). Nothing is raised here; the
orchestrator fails closed only if *nothing* valid remains (brief §22).
"""

from __future__ import annotations

import uuid

from app.context.types import AssemblyDecision, BlockOrigin, ValidatedEvidence
from app.core.logging import get_logger
from app.models.chunk import Chunk
from app.reranking.types import RerankCandidate

_logger = get_logger(__name__)


class EvidenceValidationService:
    def validate(
        self, candidates: list[RerankCandidate], *, governed: dict[uuid.UUID, Chunk]
    ) -> tuple[list[ValidatedEvidence], list[AssemblyDecision]]:
        valid: list[ValidatedEvidence] = []
        decisions: list[AssemblyDecision] = []
        for candidate in candidates:
            chunk_id = candidate.chunk.id
            fresh = governed.get(chunk_id)
            reason = self._reject_reason(fresh)
            if reason is not None:
                decisions.append(
                    AssemblyDecision(
                        stage="validation",
                        action="rejected",
                        detail=reason,
                        chunk_id=str(chunk_id),
                    )
                )
                continue
            assert fresh is not None  # noqa: S101 - guaranteed by _reject_reason
            valid.append(
                ValidatedEvidence(
                    chunk=fresh,
                    rerank_rank=candidate.final_rank,
                    cross_encoder_score=candidate.cross_encoder_score,
                    origin=BlockOrigin.RETRIEVED,
                )
            )
        return valid, decisions

    @staticmethod
    def _reject_reason(chunk: Chunk | None) -> str | None:
        if chunk is None:
            return "governance no longer valid (not in active/governed set)"
        if not chunk.content or not chunk.content.strip():
            return "chunk integrity: empty content"
        if chunk.document_id is None or chunk.document_version_id is None or not chunk.section_path:
            return "citation metadata incomplete"
        return None

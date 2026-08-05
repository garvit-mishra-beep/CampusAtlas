"""RerankValidationService — post-rerank integrity check (brief §8, §12).

The reranker must never let reordering weaken governance or corrupt citations.
After scoring/dedup/diversity, this service re-asserts, against freshly loaded
live state, that every surviving candidate:

* still passes governance (its version is still ACTIVE for the institution) —
  a candidate that fell out of governance during the request is **dropped**, never
  served (rule #3, fail-safe);
* still carries intact citation metadata (document, version, section) — a
  governed chunk missing these is a genuine integrity violation and fails closed
  with `RerankValidationError` (rule #5);
* is the **live** governed chunk (evidence is swapped for the freshly loaded row,
  never a stale copy) — so reranking demonstrably did not modify evidence
  (rule #4).

Named `RerankValidationService` rather than the brief's generic
"CandidateValidationService" because the retrieval phase already owns a
`CandidateValidationService`; two classes with one name in one namespace would be
the ambiguity this project's naming discipline avoids (documented in ADR-008).
"""

from __future__ import annotations

import uuid

from app.core.logging import get_logger
from app.reranking.errors import RerankValidationError
from app.reranking.types import RerankCandidate

_logger = get_logger(__name__)


class RerankValidationService:
    def validate(
        self,
        reranked: list[RerankCandidate],
        *,
        governed: dict[uuid.UUID, object],
    ) -> tuple[list[RerankCandidate], list[str]]:
        """Return (valid candidates, dropped chunk ids).

        `governed` maps still-governed chunk ids to their freshly loaded chunk.
        """
        valid: list[RerankCandidate] = []
        dropped: list[str] = []
        for candidate in reranked:
            chunk = candidate.chunk
            fresh = governed.get(chunk.id)
            if fresh is None:
                # Governance changed since retrieval → never serve it.
                dropped.append(str(chunk.id))
                _logger.info(
                    "reranked candidate dropped: governance changed",
                    extra={"chunk_id": str(chunk.id)},
                )
                continue
            self._assert_citation_integrity(candidate)
            # Swap in the live governed chunk: evidence is the current row, unmodified.
            candidate.candidate.chunk = fresh  # type: ignore[assignment]
            valid.append(candidate)
        return valid, dropped

    @staticmethod
    def _assert_citation_integrity(candidate: RerankCandidate) -> None:
        chunk = candidate.chunk
        if (
            chunk.document_id is None
            or chunk.document_version_id is None
            or chunk.section_path is None
        ):
            raise RerankValidationError(
                f"candidate {chunk.id} lost citation metadata during reranking"
            )

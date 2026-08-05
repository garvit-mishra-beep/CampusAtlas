"""DuplicateSuppressionService — collapse redundant evidence (brief §6).

Thin wrapper over the pure `dedup.suppress_duplicates`, so the orchestrator
depends on a service (DI, testability) rather than a module function. Holds no
state and no policy beyond what the pure function encodes.
"""

from __future__ import annotations

from app.reranking.dedup import suppress_duplicates
from app.reranking.types import RerankCandidate


class DuplicateSuppressionService:
    def suppress(self, ranked: list[RerankCandidate]) -> tuple[list[RerankCandidate], list[str]]:
        """Return (deduplicated candidates, suppressed chunk ids). Input must be
        sorted best-first."""
        return suppress_duplicates(ranked)

"""Context confidence (brief §12) — deterministic, no LLM.

Confidence answers: *how strong is the evidence in this package?* It is the mean
calibrated cross-encoder score of the retrieved blocks, scaled by citation
coverage (a package with a missing citation is less trustworthy). When reranking
fell back (no cross-encoder scores), it degrades to a fixed retrieval-only prior
scaled by coverage — never overstating confidence the model did not provide.

Bounded to [0, 1]; documented in ADR-009.
"""

from __future__ import annotations

from app.context.types import EvidenceBlock

# Confidence assigned when only retrieval ordering is available (rerank fell back).
_RETRIEVAL_ONLY_PRIOR = 0.5


def context_confidence(blocks: list[EvidenceBlock], *, coverage: float) -> float:
    if not blocks:
        return 0.0
    scores = [b.cross_encoder_score for b in blocks if b.cross_encoder_score > 0.0]
    base = (sum(scores) / len(scores)) if scores else _RETRIEVAL_ONLY_PRIOR
    return max(0.0, min(1.0, base * coverage))

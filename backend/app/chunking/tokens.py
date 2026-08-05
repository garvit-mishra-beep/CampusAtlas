"""Token estimation.

Phase 3C must not depend on BGE-M3 (that arrives in Phase 4 with embeddings), so
token counts are *estimated*. The estimator is an interface: Phase 4 swaps in the
real tokenizer without touching the chunker, and chunk boundaries stay
structural anyway — the token count only decides when a unit is oversized
(docs/05 §2.2).
"""

from __future__ import annotations

from typing import Protocol


class TokenEstimator(Protocol):
    def estimate(self, text: str) -> int: ...


class HeuristicTokenEstimator:
    """~4 characters per token — the standard rule of thumb for subword
    tokenizers on Latin-script text. Deliberately conservative: it slightly
    over-counts, so a chunk that passes the ceiling here also passes a real
    tokenizer's.
    """

    CHARS_PER_TOKEN = 4

    def estimate(self, text: str) -> int:
        if not text:
            return 0
        return max(1, -(-len(text) // self.CHARS_PER_TOKEN))  # ceil division

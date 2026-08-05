"""Deterministic token counting for budgeting (brief §9).

Reuses the chunking-phase `HeuristicTokenEstimator` (~4 chars/token) so context
budgeting and chunk sizing agree, and so assembly needs no tokenizer/model — it
stays a pure, reproducible transformation (brief: Deterministic Assembly). Chunks
also carry a real BGE-M3 `token_count` from Phase 4, but budgeting uses the
estimator for the block's *rendered* text (which may differ from the embedded
text), keeping the budget self-consistent.
"""

from __future__ import annotations

from app.chunking.tokens import HeuristicTokenEstimator

_ESTIMATOR = HeuristicTokenEstimator()


def count_tokens(text: str) -> int:
    return _ESTIMATOR.estimate(text)

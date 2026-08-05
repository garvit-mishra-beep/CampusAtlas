"""The cross-encoder provider abstraction — business logic depends on THIS.

`CrossEncoderProvider` is the seam that keeps `bge-reranker-v2-m3` out of the
service layer (brief §2). The orchestrator, batcher, and services are typed
against this interface; swapping rerankers is an adapter change plus a config
value, nothing else. No service imports FlagEmbedding.

A provider scores a *batch* of (query, passage) pairs and returns **raw** model
scores in input order. Calibration (sigmoid, thresholds, confidence) is a
separate, testable business-layer step — the provider must not pre-normalize, so
"raw scores are never exposed directly" (brief §5) is enforced by construction:
the only consumer of raw scores is `ScoreCalibrationService`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RerankPair:
    """One (query, passage) pair to score. `passage` is the prepared evidence
    text (see `preparation.build_passage`)."""

    query: str
    passage: str


class CrossEncoderProvider(ABC):
    """Scores (query, passage) relevance. Stateless w.r.t. requests, replaceable."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Stable model identifier (e.g. "BAAI/bge-reranker-v2-m3")."""

    @property
    @abstractmethod
    def version(self) -> str:
        """Reranking-contract version — bump when passage construction or
        calibration semantics change, for auditability."""

    @abstractmethod
    async def warmup(self) -> None:
        """Load and warm the model so the first real query does not pay the
        cold-start cost (brief §2, §17). Idempotent."""

    @abstractmethod
    async def health_check(self) -> bool:
        """True iff the model is loaded and can score. Never raises."""

    @abstractmethod
    async def score_batch(self, pairs: list[RerankPair]) -> list[float]:
        """Score `pairs` in one pass, returning one **raw** score per input, in
        order. Empty input → empty output.

        Raises `app.reranking.errors.ModelUnavailableError` if the model cannot
        be loaded, or `BatchInferenceError` on an inference failure — never a
        bare library exception, so the orchestrator classifies uniformly.
        """

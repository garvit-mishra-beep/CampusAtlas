"""Reranking failure taxonomy.

Two classes of failure, deliberately separated:

* **Recoverable** (`ModelUnavailableError`, `RerankTimeoutError`,
  `BatchInferenceError`) — the model could not score the candidates. The
  orchestrator catches these and returns the validated Hybrid Retrieval ordering
  unchanged (brief rule #6). Reranking is an *enhancement*; losing it degrades
  quality, never correctness.

* **Fail-closed** (`RerankValidationError`) — a candidate's citation integrity
  is corrupt. This is never masked by a fallback: serving it would violate the
  governance/citation guarantee, so it surfaces as a 500 (brief §8, rule #3, #5).
"""

from __future__ import annotations


class RerankingError(Exception):
    """Base class for reranking failures."""

    status_code = 503


class ModelUnavailableError(RerankingError):
    """The cross-encoder could not be loaded (missing extra, missing weights,
    device error). Recoverable → fall back to Hybrid ordering."""


class RerankTimeoutError(RerankingError):
    """Inference exceeded the configured timeout. Recoverable → fall back."""


class BatchInferenceError(RerankingError):
    """The provider failed while scoring a batch. Recoverable → fall back."""


class RerankValidationError(RerankingError):
    """A reranked candidate no longer passes citation validation.
    Fail closed — never fall back into serving it."""

    status_code = 500

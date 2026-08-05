"""Score calibration — raw logits → calibrated, comparable scores (brief §5).

Cross-encoder models emit an unbounded relevance logit whose scale is
model-specific and meaningless in isolation. Exposing it directly (brief §5
forbids this) would leak an implementation detail and make thresholds
un-portable across models. Calibration turns it into a bounded, monotonic
probability in [0, 1] via the logistic function — order-preserving, so it never
changes the ranking, only its interpretability.

Everything here is pure and deterministic. Determinism includes the tie-break:
equal calibrated scores are ordered by the stable key the caller supplies (chunk
id), never by input accident.
"""

from __future__ import annotations

import math


def sigmoid(x: float) -> float:
    """Logistic squashing, overflow-safe for large-magnitude logits."""
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def calibrate(raw_scores: list[float]) -> list[float]:
    """Calibrate each raw logit to a [0, 1] relevance probability."""
    return [sigmoid(s) for s in raw_scores]


def confidence(calibrated_score: float) -> float:
    """Confidence that a candidate is relevant.

    Defined as the distance of the calibrated probability from the 0.5 decision
    boundary, rescaled to [0, 1]: a score near 0 or 1 is a confident (not-)match,
    a score near 0.5 is uncertain.
    """
    return min(1.0, abs(calibrated_score - 0.5) * 2.0)

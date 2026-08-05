"""Context confidence (brief §12)."""

from __future__ import annotations

import pytest
from app.context.confidence import context_confidence

from tests.context_fixtures import make_block


def test_mean_cross_encoder_score_scaled_by_coverage() -> None:
    blocks = [make_block(content="a", score=0.8), make_block(content="b", score=0.6)]
    assert context_confidence(blocks, coverage=1.0) == pytest.approx(0.7)
    assert context_confidence(blocks, coverage=0.5) == pytest.approx(0.35)


def test_falls_back_to_retrieval_prior_when_no_scores() -> None:
    blocks = [make_block(content="a", score=0.0), make_block(content="b", score=0.0)]
    assert context_confidence(blocks, coverage=1.0) == pytest.approx(0.5)


def test_empty_is_zero() -> None:
    assert context_confidence([], coverage=1.0) == 0.0

"""Similarity math for the retrieval fallback (app.retrieval.similarity)."""

from __future__ import annotations

import math

import pytest
from app.retrieval.similarity import cosine_similarity, sparse_dot


def test_cosine_of_identical_vectors_is_one() -> None:
    assert cosine_similarity([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]) == pytest.approx(1.0)


def test_cosine_of_orthogonal_vectors_is_zero() -> None:
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)


def test_cosine_is_scale_invariant() -> None:
    a = cosine_similarity([1.0, 2.0], [2.0, 4.0])
    assert a == pytest.approx(1.0)


def test_cosine_zero_vector_is_zero_not_nan() -> None:
    result = cosine_similarity([0.0, 0.0], [1.0, 1.0])
    assert result == 0.0
    assert not math.isnan(result)


def test_cosine_dimension_mismatch_raises() -> None:
    with pytest.raises(ValueError, match="mismatched"):
        cosine_similarity([1.0], [1.0, 2.0])


def test_sparse_dot_overlapping_terms() -> None:
    assert sparse_dot({1: 0.5, 2: 0.25}, {2: 0.4, 3: 0.9}) == pytest.approx(0.25 * 0.4)


def test_sparse_dot_no_overlap_is_zero() -> None:
    assert sparse_dot({1: 0.5}, {2: 0.4}) == 0.0


def test_sparse_dot_is_symmetric() -> None:
    a, b = {1: 0.5, 5: 0.3}, {1: 0.2, 5: 0.9, 9: 0.1}
    assert sparse_dot(a, b) == pytest.approx(sparse_dot(b, a))


def test_sparse_dot_empty_is_zero() -> None:
    assert sparse_dot({}, {1: 0.5}) == 0.0

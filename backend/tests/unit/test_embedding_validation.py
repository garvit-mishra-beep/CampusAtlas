"""Embedding validation tests (brief §11).

An invalid embedding is worse than a missing one — it poisons similarity search
silently. Every rule here rejects rather than repairs.
"""

from __future__ import annotations

import math

import pytest
from app.embedding.errors import EmbeddingValidationError
from app.embedding.provider import EmbeddingResult
from app.embedding.validation import validate_embedding

from tests.embedding_fixtures import (
    FAKE_DENSE_DIM,
    embedding_settings,
    fake_dense,
    fake_sparse,
)


def _result(**overrides) -> EmbeddingResult:
    base = {
        "dense": fake_dense("hello"),
        "sparse": fake_sparse("hello"),
        "token_count": 3,
    }
    base.update(overrides)
    return EmbeddingResult(**base)


def _validate(result: EmbeddingResult, **setting_overrides) -> None:
    validate_embedding(result, settings=embedding_settings(**setting_overrides))


def test_valid_embedding_passes() -> None:
    _validate(_result())


# --- dense ------------------------------------------------------------------


def test_wrong_dense_dimension_rejected() -> None:
    with pytest.raises(EmbeddingValidationError, match="dimensions"):
        _validate(_result(dense=[0.1] * (FAKE_DENSE_DIM + 1)))


def test_nan_dense_rejected() -> None:
    dense = fake_dense("hello")
    dense[0] = math.nan
    with pytest.raises(EmbeddingValidationError, match="NaN"):
        _validate(_result(dense=dense))


def test_infinite_dense_rejected() -> None:
    dense = fake_dense("hello")
    dense[2] = math.inf
    with pytest.raises(EmbeddingValidationError, match="NaN or infinite"):
        _validate(_result(dense=dense))


def test_zero_vector_rejected() -> None:
    with pytest.raises(EmbeddingValidationError, match="zero vector"):
        _validate(_result(dense=[0.0] * FAKE_DENSE_DIM))


def test_unnormalized_dense_rejected_when_normalization_expected() -> None:
    dense = [x * 3 for x in fake_dense("hello")]
    with pytest.raises(EmbeddingValidationError, match="not unit-normalized"):
        _validate(_result(dense=dense), normalize=True)


def test_unnormalized_dense_accepted_when_normalization_disabled() -> None:
    dense = [x * 3 for x in fake_dense("hello")]
    _validate(_result(dense=dense), normalize=False)


# --- sparse -----------------------------------------------------------------


def test_empty_sparse_rejected() -> None:
    # A chunk with no lexical signal is invisible to the exact-term leg (PRD §10.2).
    with pytest.raises(EmbeddingValidationError, match="Sparse embedding is empty"):
        _validate(_result(sparse={}))


def test_sparse_over_hnsw_limit_rejected() -> None:
    too_many = dict.fromkeys(range(6), 0.5)
    with pytest.raises(EmbeddingValidationError, match="HNSW limit"):
        _validate(_result(sparse=too_many), max_sparse_terms=5)


def test_sparse_term_outside_vocabulary_rejected() -> None:
    with pytest.raises(EmbeddingValidationError, match="outside the vocabulary"):
        _validate(_result(sparse={999_999: 0.5}))


def test_sparse_nan_weight_rejected() -> None:
    with pytest.raises(EmbeddingValidationError, match="NaN or infinite weights"):
        _validate(_result(sparse={1: math.nan}))


def test_sparse_non_positive_weight_rejected() -> None:
    with pytest.raises(EmbeddingValidationError, match="non-positive weight"):
        _validate(_result(sparse={1: 0.0}))


# --- checksum ---------------------------------------------------------------


def test_checksum_mismatch_rejected() -> None:
    with pytest.raises(EmbeddingValidationError, match="checksum mismatch"):
        validate_embedding(
            _result(),
            settings=embedding_settings(),
            expected_checksum="a" * 64,
            actual_checksum="b" * 64,
        )


def test_matching_checksum_passes() -> None:
    validate_embedding(
        _result(),
        settings=embedding_settings(),
        expected_checksum="a" * 64,
        actual_checksum="a" * 64,
    )

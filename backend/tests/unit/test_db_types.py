"""Portable column types (app.db.types).

The Postgres branches never execute against the SQLite test database, so they are
exercised here directly — otherwise a bug in the pgvector binding would only
surface in production.
"""

from __future__ import annotations

import pytest
from app.db.types import DenseVector, SparseVector, TSVector
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.types import Text

PG = postgresql.dialect()
LITE = sqlite.dialect()


# --- dense ------------------------------------------------------------------


def test_dense_renders_native_vector_on_postgres() -> None:
    from pgvector.sqlalchemy import Vector

    impl = DenseVector(1024).load_dialect_impl(PG)
    assert isinstance(impl, Vector)


def test_dense_falls_back_to_json_elsewhere() -> None:
    from sqlalchemy import JSON

    impl = DenseVector(1024).load_dialect_impl(LITE)
    assert isinstance(impl, JSON)


@pytest.mark.parametrize("dialect", [PG, LITE])
def test_dense_binds_a_plain_list(dialect) -> None:
    assert DenseVector(3).process_bind_param([0.1, 0.2, 0.3], dialect) == [0.1, 0.2, 0.3]


def test_dense_bind_none_is_none() -> None:
    assert DenseVector(3).process_bind_param(None, PG) is None
    assert DenseVector(3).process_result_value(None, PG) is None


def test_dense_result_is_always_list_of_float() -> None:
    # pgvector hands back a numpy-like sequence; JSON hands back a list.
    result = DenseVector(3).process_result_value((1, 2, 3), PG)
    assert result == [1.0, 2.0, 3.0]
    assert all(isinstance(x, float) for x in result)


# --- sparse -----------------------------------------------------------------


def test_sparse_renders_native_sparsevec_on_postgres() -> None:
    from pgvector.sqlalchemy import SPARSEVEC

    assert isinstance(SparseVector(1000).load_dialect_impl(PG), SPARSEVEC)


def test_sparse_falls_back_to_json_elsewhere() -> None:
    from sqlalchemy import JSON

    assert isinstance(SparseVector(1000).load_dialect_impl(LITE), JSON)


def test_sparse_binds_a_pgvector_object_on_postgres() -> None:
    from pgvector import SparseVector as PgSparseVector

    bound = SparseVector(10).process_bind_param({1: 0.5, 7: 0.25}, PG)
    assert isinstance(bound, PgSparseVector)
    assert bound.indices() == [1, 7]
    assert bound.dimensions() == 10


def test_sparse_binds_string_keyed_json_elsewhere() -> None:
    # JSON object keys must be strings.
    assert SparseVector(10).process_bind_param({1: 0.5}, LITE) == {"1": 0.5}


def test_sparse_bind_none_is_none() -> None:
    assert SparseVector(10).process_bind_param(None, PG) is None
    assert SparseVector(10).process_result_value(None, PG) is None


def test_sparse_result_from_pgvector_object() -> None:
    from pgvector import SparseVector as PgSparseVector

    value = PgSparseVector({1: 0.5, 7: 0.25}, 10)
    assert SparseVector(10).process_result_value(value, PG) == {1: 0.5, 7: 0.25}


def test_sparse_result_coerces_json_keys_back_to_int() -> None:
    assert SparseVector(10).process_result_value({"1": 0.5}, LITE) == {1: 0.5}


# --- tsvector ---------------------------------------------------------------


def test_tsvector_renders_native_on_postgres_and_text_elsewhere() -> None:
    assert isinstance(TSVector().load_dialect_impl(PG), TSVECTOR)
    assert isinstance(TSVector().load_dialect_impl(LITE), Text)

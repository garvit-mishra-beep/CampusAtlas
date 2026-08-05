"""Portable column types for the semantic index.

Postgres is the production store (ADR-001) and the only place `vector`,
`sparsevec` and `tsvector` exist. The test database is in-memory SQLite, so each
type here is a `TypeDecorator` that renders the native pgvector/PG type on
Postgres and a JSON/Text fallback elsewhere.

This keeps ONE model definition. Without it the schema would have to be
duplicated per dialect, which is exactly how an index drifts from the rows it
indexes.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, Text
from sqlalchemy.engine.interfaces import Dialect
from sqlalchemy.types import TypeDecorator, TypeEngine

_POSTGRES = "postgresql"


class DenseVector(TypeDecorator[list[float]]):
    """`vector(dim)` on Postgres, a JSON array elsewhere.

    Python side is always a plain `list[float]` — callers never touch a pgvector
    object, so the domain stays free of the storage library.
    """

    impl = JSON
    cache_ok = True

    def __init__(self, dim: int) -> None:
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        if dialect.name == _POSTGRES:
            from pgvector.sqlalchemy import Vector

            return dialect.type_descriptor(Vector(self.dim))
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value: list[float] | None, dialect: Dialect) -> Any:
        if value is None:
            return None
        return list(value)

    def process_result_value(self, value: Any, dialect: Dialect) -> list[float] | None:
        if value is None:
            return None
        # pgvector returns a numpy array; JSON returns a list.
        return [float(x) for x in value]


class SparseVector(TypeDecorator[dict[int, float]]):
    """`sparsevec(dim)` on Postgres, a JSON object elsewhere.

    Python side is a `{term_id: weight}` mapping — the shape BGE-M3 produces and
    the shape validation reasons about. JSON object keys are strings, so they are
    coerced back to `int` on read.
    """

    impl = JSON
    cache_ok = True

    def __init__(self, dim: int) -> None:
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        if dialect.name == _POSTGRES:
            from pgvector.sqlalchemy import SPARSEVEC

            return dialect.type_descriptor(SPARSEVEC(self.dim))
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value: dict[int, float] | None, dialect: Dialect) -> Any:
        if value is None:
            return None
        if dialect.name == _POSTGRES:
            from pgvector import SparseVector as PgSparseVector

            return PgSparseVector({int(k): float(v) for k, v in value.items()}, self.dim)
        return {str(k): float(v) for k, v in value.items()}

    def process_result_value(self, value: Any, dialect: Dialect) -> dict[int, float] | None:
        if value is None:
            return None
        if hasattr(value, "indices") and hasattr(value, "values"):
            return {int(i): float(v) for i, v in zip(value.indices(), value.values(), strict=True)}
        return {int(k): float(v) for k, v in value.items()}


class TSVector(TypeDecorator[str]):
    """`tsvector` on Postgres, `Text` elsewhere.

    Read-only from the application's point of view: on Postgres the column is
    GENERATED from the row (see migration 0006), so it can never disagree with
    `content`. Nothing binds a value to it.
    """

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect: Dialect) -> TypeEngine[Any]:
        if dialect.name == _POSTGRES:
            from sqlalchemy.dialects.postgresql import TSVECTOR

            return dialect.type_descriptor(TSVECTOR())
        return dialect.type_descriptor(Text())

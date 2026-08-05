"""Context ordering (brief §10)."""

from __future__ import annotations

import uuid

from app.context.ordering import order_blocks
from app.context.types import OrderingStrategy

from tests.context_fixtures import make_block


def test_rerank_strategy_orders_by_rank() -> None:
    a = make_block(content="a", rerank_rank=3)
    b = make_block(content="b", rerank_rank=1)
    c = make_block(content="c", rerank_rank=2)
    ordered, _ = order_blocks([a, b, c], OrderingStrategy.RERANK)
    assert [x.rerank_rank for x in ordered] == [1, 2, 3]


def test_groups_stay_contiguous() -> None:
    v = uuid.uuid4()
    # A grouped rule+exception (rank 3,4) and a standalone higher-ranked block.
    top = make_block(content="top", rerank_rank=1)
    rule = make_block(content="rule", rerank_rank=3, group_id=1, version_id=v, chunk_index=0)
    exc = make_block(content="exc", rerank_rank=4, group_id=1, version_id=v, chunk_index=1)
    ordered, _ = order_blocks([rule, top, exc], OrderingStrategy.RERANK)
    ids = [o.text for o in ordered]
    # top leads (rank 1); the group stays adjacent, in document order.
    assert ids == ["top", "rule", "exc"]


def test_document_strategy_orders_by_document_then_section() -> None:
    d1, d2 = uuid.UUID(int=1), uuid.UUID(int=2)
    v1, v2 = uuid.UUID(int=11), uuid.UUID(int=12)
    a = make_block(content="d2c0", document_id=d2, version_id=v2, chunk_index=0, rerank_rank=1)
    b = make_block(content="d1c1", document_id=d1, version_id=v1, chunk_index=1, rerank_rank=2)
    c = make_block(content="d1c0", document_id=d1, version_id=v1, chunk_index=0, rerank_rank=3)
    ordered, _ = order_blocks([a, b, c], OrderingStrategy.DOCUMENT)
    assert [x.text for x in ordered] == ["d1c0", "d1c1", "d2c0"]

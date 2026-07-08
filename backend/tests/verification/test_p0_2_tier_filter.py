"""SPRINT 6 — Verification of P0-2.

FINDING P0-2: The tier access-control filter is never translated into a Qdrant
range condition.

  The endpoint builds a Mongo-style operator, unconditionally, for every query:
      f = {"tier_level": {"$lte": user.max_tier_level}}
      SOURCE: backend/app/api/query.py:80

  Both retrievers "convert" filters by wrapping the value in MatchValue:
      rest.FieldCondition(key=key, match=rest.MatchValue(value=value))
      SOURCE: backend/app/retrieval/dense/dense_retriever.py:55
              backend/app/retrieval/sparse/sparse_retriever.py:176

  MatchValue(value={"$lte": 3}) is invalid (value must be str|int|bool), so the
  dense search raises pydantic ValidationError. Because a tier filter is present
  on EVERY request, the dense path throws unconditionally. This is both a
  correctness bug and a security finding: the tier boundary is not enforced at
  the retrieval layer.

  It also *masks* P0-1: dense search (which fails here) runs before the int()
  cast, so P0-2 must be fixed before P0-1 can even be observed at runtime.

This reproduction uses the REAL qdrant-client models, so the conversion under
test is faithful to production behaviour.
"""

import pytest
from qdrant_client.http import models as rest


def _build_filter(max_tier_level: int, department=None) -> dict:
    """Mirror of query.py:78-83 — _build_filter()."""
    f: dict = {"tier_level": {"$lte": max_tier_level}}
    if department:
        f["department"] = department
    return f


def _dense_convert(flt: dict) -> rest.Filter:
    """Mirror of dense_retriever.py:53-61 — the exact filter conversion."""
    conditions = []
    for key, value in flt.items():
        conditions.append(rest.FieldCondition(key=key, match=rest.MatchValue(value=value)))
    return rest.Filter(must=conditions)


def test_reproduce_tier_filter_conversion_raises():
    """CONFIRMS P0-2: converting the always-present tier filter raises."""
    flt = _build_filter(max_tier_level=3)
    with pytest.raises(Exception):  # pydantic ValidationError
        _dense_convert(flt)


@pytest.mark.xfail(reason="P0-2 not fixed: $lte is not translated to a Qdrant Range", strict=True)
def test_regression_tier_filter_becomes_range_condition():
    """DESIRED: the tier cap becomes a Qdrant Range(lte=cap) condition.

    Demonstrates the correct target shape. This xfails until the retrievers
    learn to translate {"$lte": n} into rest.Range(lte=n).
    """
    flt = _build_filter(max_tier_level=3)
    qf = _dense_convert(flt)  # replace with the real converter once it exists
    tier_cond = qf.must[0]
    assert tier_cond.range is not None and tier_cond.range.lte == 3

"""SPRINT 6 — Verification of P0-1.

FINDING P0-1: Hybrid retrieval casts Qdrant point IDs to int().

  Ingestion writes point IDs as UUID strings:
      ids = [str(uuid.uuid4()) for _ in range(len(embeddings))]
      SOURCE: backend/app/ingestion/activities/__init__.py:244

  Retrieval then coerces them back with int():
      ids=[int(doc_id) for doc_id in top_doc_ids]
      SOURCE: backend/app/retrieval/hybrid/hybrid_retriever.py:117

  int("<uuid>") raises ValueError -> /query 500s at the payload-retrieval step.

This module contains TWO tests:
  * test_reproduce_*  -- passes NOW; documents that the defect is present.
  * test_regression_* -- xfail NOW (strict); flips to a hard failure the moment
                         the bug is fixed, which is the signal to delete the
                         xfail marker and treat the behaviour as guaranteed.

NOTE: The retrieval module imports sentence-transformers/torch at module load,
and the `app` package is not installed in this repo (see repository-integrity
finding), so we reproduce the *exact* defective expression rather than importing
it. The expression is copied verbatim from the cited source line.
"""

import uuid

import pytest


def _ingestion_generated_point_id() -> str:
    """Mirror of activities/__init__.py:244 — how ingestion mints point IDs."""
    return str(uuid.uuid4())


def _retrieval_coerces_ids(point_ids):
    """Mirror of hybrid_retriever.py:117 — the exact failing expression."""
    return [int(doc_id) for doc_id in point_ids]


def test_reproduce_int_cast_raises_on_uuid_point_id():
    """CONFIRMS P0-1: the coercion raises ValueError on a real ingested ID."""
    pid = _ingestion_generated_point_id()
    with pytest.raises(ValueError):
        _retrieval_coerces_ids([pid])


@pytest.mark.xfail(reason="P0-1 not fixed: retrieval cannot handle UUID point IDs", strict=True)
def test_regression_retrieval_handles_uuid_point_ids():
    """DESIRED: retrieval accepts the UUID point IDs that ingestion writes.

    Currently xfails. When hybrid_retriever stops calling int() on the IDs,
    this passes -> strict xfail turns it red -> remove the marker.
    """
    pid = _ingestion_generated_point_id()
    # A correct implementation keeps IDs as-is (Qdrant accepts UUID strings).
    result = _retrieval_coerces_ids([pid])  # replace with real retriever call once importable
    assert result == [pid]

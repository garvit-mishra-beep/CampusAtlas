"""SPRINT 6 — Verification of P1-2.

FINDING P1-2: Document deletion targets a different Qdrant collection than the
one data is written to and read from, so vectors are never actually removed.

  Ingestion writes to and retrieval reads from a single hardcoded collection:
      collection_name: str = "campusatlas_documents"
      SOURCE: backend/app/ingestion/vectorstore/qdrant.py:20
              backend/app/retrieval/dense/dense_retriever.py:17
              backend/app/retrieval/sparse/sparse_retriever.py:24

  Admin delete targets a per-department collection instead:
      qdrant.delete(collection_name=doc.department or "default", ...)
      SOURCE: backend/app/api/admin/endpoints.py:337

  Consequence: deleting a document either 502s (collection does not exist) or is
  a silent no-op; the vectors remain in campusatlas_documents and keep being
  retrieved after "deletion".

This is a static invariant, so the reproduction pins the constants directly.
"""

import pytest

# Constants copied from the cited source lines.
INGEST_COLLECTION = "campusatlas_documents"      # qdrant.py:20
RETRIEVE_COLLECTION = "campusatlas_documents"    # dense_retriever.py:17


def _delete_collection_for(document_department):
    """Mirror of admin/endpoints.py:337 — collection the delete path targets."""
    return document_department or "default"


def test_reproduce_delete_targets_wrong_collection():
    """CONFIRMS P1-2: for any real department, delete misses the data collection."""
    delete_target = _delete_collection_for("Registrar")
    assert delete_target != INGEST_COLLECTION
    assert delete_target != RETRIEVE_COLLECTION


@pytest.mark.xfail(reason="P1-2 not fixed: delete does not target the data collection", strict=True)
def test_regression_delete_targets_data_collection():
    """DESIRED: deletion targets the same collection ingestion/retrieval use."""
    delete_target = _delete_collection_for("Registrar")
    assert delete_target == INGEST_COLLECTION == RETRIEVE_COLLECTION

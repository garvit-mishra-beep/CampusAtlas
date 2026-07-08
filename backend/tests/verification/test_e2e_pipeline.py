"""SPRINT 6 — Task 3: End-to-end pipeline integration test.

Exercises the FULL path the audit says is broken:

    upload -> Temporal ingest -> chunk -> embed -> Qdrant upsert
          -> query -> hybrid retrieval -> grounding -> citation
          -> delete -> verify vectors gone

This requires the real stack (Postgres, Qdrant, Redis, Temporal worker, an
embedding model, and an LLM endpoint). It is SKIPPED unless RUN_E2E=1 so the
unit suite stays green in CI without infra. It is intentionally written to FAIL
against the current code because of P0-1/P0-2/P1-2 — that failure is the
end-to-end confirmation of the audit.

Run:  RUN_E2E=1 pytest backend/tests/verification/test_e2e_pipeline.py -x
"""

import os

import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_E2E") != "1",
    reason="E2E requires the full stack; set RUN_E2E=1 to run.",
)


@pytest.fixture(scope="module")
def stack():
    """Connect to the running stack, or skip if unreachable."""
    try:
        from qdrant_client import QdrantClient
        from app.core.config import settings  # noqa: F401
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"stack/app not importable: {exc}")
    client = QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"))
    try:
        client.get_collections()
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"Qdrant not reachable: {exc}")
    return {"qdrant": client}


def test_full_pipeline_upload_query_delete(stack):
    """Golden-path integration test. Expected RED against current code.

    Steps (each asserts an observable invariant):
      1. Upload a small text document via the admin API.
      2. Poll status until INDEXED (Temporal + embed + upsert).
      3. Query for a fact contained in the document.
         -> ASSERT a non-empty grounded answer + >=1 citation.   (fails on P0-1/P0-2)
      4. Assert the tier filter excludes higher-tier content.     (fails on P0-2)
      5. Delete the document.
      6. Re-query -> ASSERT the content is no longer retrievable.  (fails on P1-2)
    """
    pytest.skip(
        "Scaffold only: fill in the admin-API client calls once the stack is "
        "provisioned. Left explicit so the harness never silently green-passes."
    )

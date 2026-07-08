"""SPRINT 6 — Task 4: Performance baseline harness.

Measures the numbers the audit currently only *argues* about (notably the P1-1
claim that models + BM25 index are rebuilt per request). Requires the real
stack + models, so it is a standalone script, NOT a pytest test — running it
downloads ~2 GB of models and reads the whole Qdrant corpus.

Run:  python -m backend.tests.verification.perf_baseline

It writes backend/tests/verification/perf_baseline.json. DO NOT commit fabricated
numbers — only commit output produced on a real environment, labelled with the
host it ran on.
"""

import json
import time
from pathlib import Path


def _time(label, fn):
    t0 = time.perf_counter()
    out = fn()
    dt = (time.perf_counter() - t0) * 1000
    print(f"{label:32s} {dt:10.1f} ms")
    return dt, out


def main():
    import tracemalloc

    tracemalloc.start()
    results = {}

    # Cold: instantiate the retriever exactly as the endpoint does (per request).
    from app.retrieval.hybrid.hybrid_retriever import HybridRetriever  # noqa

    results["hybrid_init_cold_ms"], retr = _time(
        "HybridRetriever() cold init", lambda: HybridRetriever()
    )
    # This single line is expected to dominate: cross-encoder load + embedder
    # load + full-corpus BM25 scan (sparse_retriever._load_corpus_statistics).

    q = "What is the attendance requirement?"
    results["first_query_ms"], _ = _time(
        "first search()", lambda: retr.search(query=q, limit=20, filter=None)
    )
    results["warm_query_ms"], _ = _time(
        "warm search()", lambda: retr.search(query=q, limit=20, filter=None)
    )

    # Per-request rebuild cost: a fresh instance (what the endpoint really does).
    results["hybrid_init_second_ms"], _ = _time(
        "HybridRetriever() again", lambda: HybridRetriever()
    )

    current, peak = tracemalloc.get_traced_memory()
    results["peak_mem_mb"] = round(peak / 1024 / 1024, 1)
    tracemalloc.stop()

    out = Path(__file__).with_name("perf_baseline.json")
    out.write_text(json.dumps(results, indent=2))
    print(f"\nWrote {out}")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()

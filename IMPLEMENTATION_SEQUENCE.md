# Implementation Sequence

This document outlines the exact order in which the changes described in **PHASE0_EVALUATION_IMPLEMENTATION.md** and **PHASE1_SPARSE_RETRIEVAL_IMPLEMENTATION.md** should be applied, together with their dependencies.  Treat each bullet as a discrete task that can be assigned to a developer; the list assumes a single team working sequentially, but many items can be parallelized where dependencies allow.

---

## Prerequisites (must be completed before any code change)

1. **Feature branch** created from `main` (e.g., `feature/sparse-retriever-redis`).
2. Ensure a **development Redis instance** is running (via `docker compose up -d redis` or local `redis-server`).
3. Verify that the existing test suite passes (`pytest`).
4. Tag the current release as a baseline (e.g., `v0.9.0-baseline`) for later rollback comparison.

---

## Phase 0 – Evaluation Framework (no production code changes)

| Step | Description | Dependencies |
|------|-------------|--------------|
| 0.1 | Create directory `evaluation/` and sub‑directories `datasets/`, `reports/`. | – |
| 0.2 | Define JSON schema for question files (as per Phase 0 doc). | – |
| 0.3 | Populate **at least one** dataset file (e.g., `admissions.json`) with ~20‑30 questions to verify the framework works. | 0.1‑0.2 |
| 0.4 | Implement `metrics.py` (pure Python functions). | – |
| 0.5 | Implement `benchmark.py` ( HTTP client, reporting, CI mode ). | 0.4, (optional) access to a running API for smoke test |
| 0.6 | Implement `retrieval_eval.py` (retrieval‑only mode). | 0.4 |
| 0.7 | Add unit tests for metric functions (`tests/test_metrics.py`). | 0.4 |
| 0.8 | Run the benchmark against a **staging** deployment of the current code to generate the first baseline report (`reports/2026-07-04-baseline.html`). | 0.5‑0.7 |
| 0.9 | Commit the baseline report and the empty/new dataset files to the branch. | 0.8 |
| 0.10 | Add a GitHub Action workflow (`.github/workflows/eval.yml`) that runs the benchmark in CI mode (`CI=true`) and fails on > 2 % regression. | 0.5‑0.9 |

*Outcome*: A working measurement system that can be run locally and in CI, producing repeatable numbers before we touch retrieval logic.

---

## Phase 1 – Sparse Retriever Replacement

| Step | Description | Dependencies |
|------|-------------|--------------|
| 1.1 | Add the new setting `SPARSE_REDIS_PREFIX` to `app/core/config.py`. | – |
| 1.2 | Ensure `requirements.txt` lists `redis>=4.5.0` (add if missing). | – |
| 1.3 | Create `app/retrieval/sparse/redis_bm25.py` with the full implementation (see Phase 1 blueprint). | 1.1‑1.2 |
| 1.4 | Replace `app/retrieval/sparse/sparse_retriever.py` with the wrapper version (see Phase 1 blueprint). | 1.3 |
| 1.5 | Modify `app/ingestion/activities/upsert_vectors_activity.py`: <br>  • Import `SparseRetriever` from the new location.<br>  • Inside the loop that builds payloads for each chunk, call `sparse_retriever.add_document(doc_id=ids[idx], text=chunk[\"text\"], metadata=payload)`. | 1.4 |
| 1.6 | (Optional) Create the one‑off backfill script `scripts/backfill_bm25.py`. | 1.4 |
| 1.7 | Update `.env.example` with a comment line illustrating the new setting (not required for function). | 1.1 |
| 1.8 | Write unit tests: <br>  • `tests/test_sparse_redis_bm25.py` <br>  • `tests/test_sparse_wrapper.py` <br>  • `tests/test_id_consistency.py` | 1.4‑1.5 |
| 1.9 | Write integration test `tests/test_sparse_integration.py` that spins up Redis + Qdrant (via docker‑compose), ingests a few documents, and checks that search returns expected IDs. | 1.4‑1.5, 1.8 |
| 1.10 | Run the **local test suite**: `pytest -q`. All tests must pass. | 1.1‑1.9 |
| 1.11 | Execute the backfill script against a **staging** copy of the Qdrant collection to populate the Redis index. | 1.6 (if used) |
| 1.12 | Run the evaluation benchmark (from Phase 0) against the staging system to confirm that retrieval metrics are **equal or better** than the baseline (allow ≤ 2 % variance due to floating point). | 1.11 |
| 1.13 | If metrics look good, promote the branch to a **pre‑merge** state and request review. | 1.10‑1.12 |
| 1.14 | After code review and approval, merge into `main`. | 1.13 |
| 1.15 | On `main`, trigger `main`, run the benchmark again to create a new official baseline (store under `evaluation/reports/`). | 1.14 |
| 1.16 | Document the change in an ADR (e.g., `docs/ADR-001-sparse-retriever-redis.md`). | 1.14 |

**Parallelizable items**: Steps 0.1‑0.10 (Phase 0) can be done concurrently with steps 1.1‑1.4 (initial skeleton of the new files) because they do not touch the same source files. However, the actual replacement of `sparse_retriever.py` (step 1.4) must wait until the evaluation framework is ready, so that we can verify correctness immediately after the swap.

---

## Post‑Merge Activities (Optional Further Improvements)

| Step | Description |
|------|-------------|
| P2.1 | Implement per‑field Redis sets (e.g., `dept:CS`) to enable fast metadata filtering instead of post‑filter. |
| P2.2 | Replace the naive BM25 scoring loop with a Lua script for reduced round‑trips. |
| P2.3 | Add soft‑deletes / tombstone handling for document updates / removals. |
| P2.4 | Benchmark and tune `k1` and `b` parameters on a validation set. |
| P2.5 | Experiment with alternative back‑ends (Elasticsearch, OpenSearch) via an abstraction layer if future scaling demands exceed Redis capabilities. |

These are **outside** the scope of the immediate Phase 1 effort but are natural next steps once the baseline is solid.

---
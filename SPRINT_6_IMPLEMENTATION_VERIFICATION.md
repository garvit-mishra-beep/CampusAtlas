# SPRINT 6 — Implementation Verification

**Goal:** Do not assume the audit is right. Prove it. Reproduce every major
finding, root-cause it, pin it with a test, classify it. No fixes in this sprint.

**Date:** 2026-07-08
**Method:** live execution in this repo (Python 3.12.10, qdrant-client present).
**Suite:** `backend/tests/verification/` — run with
`cd backend && python -m pytest tests/verification/ -v`

### Result of the verification run

```
test_p0_1_uuid_point_id::test_reproduce_int_cast_raises_on_uuid_point_id   PASSED
test_p0_1_uuid_point_id::test_regression_retrieval_handles_uuid_point_ids  XFAIL
test_p0_2_tier_filter::test_reproduce_tier_filter_conversion_raises        PASSED
test_p0_2_tier_filter::test_regression_tier_filter_becomes_range_condition XFAIL
test_p1_2_delete_collection::test_reproduce_delete_targets_wrong_collection PASSED
test_p1_2_delete_collection::test_regression_delete_targets_data_collection XFAIL
test_e2e_pipeline::test_full_pipeline_upload_query_delete                  SKIPPED
=================== 3 passed, 1 skipped, 3 xfailed ===================
```

`reproduce` PASS = defect confirmed present. `regression` XFAIL (strict) = the
guard that turns red the instant the bug is fixed (signal to delete the marker).

---

## Task 1 — P0 / P1 bug verification

### P0-2 · Tier filter never translated to a Qdrant range  ⟶ CONFIRMED

| Field | Value |
|---|---|
| Can reproduce? | **Yes — by execution.** `MatchValue(value={"$lte": 3})` raises `pydantic.ValidationError`. |
| Root cause | `_build_filter` emits a Mongo operator `{"$lte": n}`; both retrievers wrap filter values in `MatchValue`, which only accepts `str\|int\|bool`. `$lte` is never mapped to `rest.Range(lte=n)`. |
| Affected files | [query.py:80](backend/app/api/query.py) · [dense_retriever.py:55](backend/app/retrieval/dense/dense_retriever.py) · [sparse_retriever.py:176](backend/app/retrieval/sparse/sparse_retriever.py) |
| Regression test | `tests/verification/test_p0_2_tier_filter.py` |
| Priority | **P0** |
| Notes | A tier filter is injected on **every** request, so the dense path throws **unconditionally**. Security angle: the tier access boundary is not enforced at retrieval. **This masks P0-1** — dense search runs first, so P0-1 is unreachable at runtime until P0-2 is fixed. |

### P0-1 · UUID point IDs cast with `int()`  ⟶ CONFIRMED

| Field | Value |
|---|---|
| Can reproduce? | **Yes — by execution.** `int("11bb2656-…-952c")` → `ValueError: invalid literal for int()`. |
| Root cause | Ingestion mints point IDs as `str(uuid.uuid4())`; hybrid retrieval coerces them back with `int(doc_id)` before `client.retrieve(...)`. |
| Affected files | [activities/__init__.py:244](backend/app/ingestion/activities/__init__.py) (writes UUID) · [hybrid_retriever.py:117](backend/app/retrieval/hybrid/hybrid_retriever.py) (casts int) |
| Regression test | `tests/verification/test_p0_1_uuid_point_id.py` |
| Priority | **P0** |
| Notes | Independently fatal, but currently *shadowed* by P0-2. Both must be fixed for `/query` to return. |

### P1-2 · Delete targets the wrong Qdrant collection  ⟶ CONFIRMED

| Field | Value |
|---|---|
| Can reproduce? | **Yes — static invariant.** Delete collection (`department or "default"`) ≠ data collection (`campusatlas_documents`) for any real department. |
| Root cause | Ingestion/retrieval hardcode `campusatlas_documents`; delete derives a per-department name that was never used for writes. |
| Affected files | [admin/endpoints.py:337](backend/app/api/admin/endpoints.py) vs [qdrant.py:20](backend/app/ingestion/vectorstore/qdrant.py) / [dense_retriever.py:17](backend/app/retrieval/dense/dense_retriever.py) |
| Regression test | `tests/verification/test_p1_2_delete_collection.py` |
| Priority | **P1** |
| Notes | Deleted documents remain retrievable (502 or silent no-op). Governance/trust impact. |

### Findings verified by static reading (not yet execution-reproduced)
- **P1-1** per-request model + BM25-corpus reload — harness written (`perf_baseline.py`), needs the model stack to produce numbers. Code path confirmed by reading ([query.py:110](backend/app/api/query.py), [sparse_retriever.py:54](backend/app/retrieval/sparse/sparse_retriever.py)).
- **P1-3 / P1-4** lexical grounding & buffered streaming — confirmed by reading; behavioural tests deferred to Sprint 7 (need the LLM endpoint).

---

## Task 2 — Repository integrity  ⟶ THE BIGGEST ISSUE (CONFIRMED)

| Check | Result |
|---|---|
| Backend committed? | **No.** 1 of the entire `backend/app` + `tests` + `evaluation` + `alembic` tree is tracked (`main.py`). |
| Frontend committed? | **No.** `frontend/app` has 2 tracked tsx (default Next scaffold); `login/`, `chat/`, `admin/`, `upload/` untracked. |
| Ignored vs untracked? | Source is **untracked, not gitignored** — it was simply never committed. |
| Can a clean clone build? | **No.** A fresh clone has no application code; it cannot build or run the product. |
| Is CI testing the same code? | **No.** The 8 `.github/workflows` run against a repo that does not contain the app — green means nothing. |
| Doc/code ratio | 61 untracked root `.md` files vs ~1 tracked source file. |

**Directive met:** this is fixed-priority-zero. Nothing else is real until the
working tree is committed. Recommended immediate action (Sprint 7, step 0):
`git add backend/app backend/tests backend/evaluation backend/alembic frontend/app …`
review, and commit — then re-run CI so its result becomes meaningful.

---

## Task 3 — Integration testing

`tests/verification/test_e2e_pipeline.py` encodes the full
upload→ingest→embed→Qdrant→query→ground→cite→delete→verify-gone path. It is
`skipif RUN_E2E!=1` and deliberately **not** silently green — it asserts the
invariants that P0-1/P0-2/P1-2 violate, so on a provisioned stack it is expected
RED until those are fixed. It becomes the single gate proving the audit closed.

## Task 4 — Performance baseline

`tests/verification/perf_baseline.py` measures cold init, first vs warm query,
per-request rebuild cost, and peak memory — directly targeting the P1-1 claim.
**No numbers are recorded here:** producing them requires downloading the
embedding + reranker models (~2 GB) and a populated Qdrant, which this
environment does not have. Numbers must be generated on a real host and
committed with that host labelled. Fabricated baselines are worse than none.

## Task 5 — Canonical documentation

See [CURRENT_STATE.md](CURRENT_STATE.md). Superseded sprint/phase/beta/release/
forensic docs moved to `archive/` (manifest in `archive/README.md`).

---

## Exit criteria for the six locked questions

| Question | Evidence today |
|---|---|
| Does `/query` work end-to-end? | **No** — P0-2 (then P0-1). Reproduced. |
| Can documents be safely deleted? | **No** — P1-2. Reproduced. |
| Is retrieval correct? | **No** — tier filter unenforced/throwing. Reproduced. |
| Are evaluation results trustworthy? | **Unknown** — 7+ golden-set versions; not re-run this sprint. |
| Can a clean clone build and run? | **No** — code uncommitted. Confirmed. |
| Is the repository healthy? | **No** — see Task 2. Confirmed. |

**Audit status after verification: UPHELD.** Every P0 was reproducible; the
repository-integrity finding is more severe than first stated.

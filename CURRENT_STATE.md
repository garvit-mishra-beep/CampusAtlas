# CampusAtlas — Current State

Facts only. No roadmap, no marketing. Every claim is backed by code or by a
reproduced test in `backend/tests/verification/`. Last verified: **2026-07-08**.

Status keys: **Verified** (works, evidenced) · **Partial** (implemented, flawed)
· **Broken** (reproduced failure) · **Planned** (not implemented).

---

## Broken (reproduced)

| Item | Evidence |
|---|---|
| `/query` end-to-end | Tier filter (`{"$lte": n}`) is passed to `MatchValue` → `ValidationError` on every request. `test_p0_2_tier_filter.py`. Ref [dense_retriever.py:55](backend/app/retrieval/dense/dense_retriever.py). |
| Hybrid retrieval on real data | Point IDs are UUID strings; retrieval does `int(doc_id)` → `ValueError`. `test_p0_1_uuid_point_id.py`. Ref [hybrid_retriever.py:117](backend/app/retrieval/hybrid/hybrid_retriever.py). |
| Tier-based access control at retrieval | Same root cause as above; the tier cap is never enforced as a range. |
| Document deletion | Delete targets `department or "default"`, not the data collection `campusatlas_documents`. Vectors are never removed. `test_p1_2_delete_collection.py`. Ref [admin/endpoints.py:337](backend/app/api/admin/endpoints.py). |
| Repository build reproducibility | Backend `app/` and most of `frontend/app/` are uncommitted; a clean clone cannot build. Ref `SPRINT_6_IMPLEMENTATION_VERIFICATION.md` Task 2. |

## Partial (implemented, flawed)

| Item | Gap |
|---|---|
| Grounding verification | Lexical only (`SequenceMatcher` + word overlap), not semantic. Can pass hallucinations reusing vocabulary. [grounding.py:190](backend/app/generation/grounding.py). |
| Confidence score | Heuristic `0.6·retention + 0.4·source_utilization`; unrelated to factual correctness. [service.py:324](backend/app/generation/service.py). |
| Streaming | LLM output is fully buffered, then grounded, then emitted as sentence chunks — not token streaming. [service.py:226](backend/app/generation/service.py). |
| Retrieval performance | `HybridRetriever` built per request; reranker + embedder reloaded and the whole BM25 corpus re-scanned each query. Not yet measured. [query.py:110](backend/app/api/query.py), [sparse_retriever.py:54](backend/app/retrieval/sparse/sparse_retriever.py). |
| Prompt-injection filter | Regex denylist; trivially bypassed. Honestly labelled "secondary defense". [input_sanitizer.py:18](backend/app/services/input_sanitizer.py). |
| Evaluation framework | Runners exist and are CI-wired, but the golden set has 7+ divergent versions; trustworthiness not established. `backend/evaluation/`. |

## Verified (works, evidenced by reading)

| Item | Evidence |
|---|---|
| JWT auth (HS256, bcrypt, role + tier claims) | [auth.py](backend/app/core/auth.py) |
| Admin RBAC gating (`require_role("admin")`) | [admin/router.py](backend/app/api/admin/router.py), endpoints |
| Upload validation (magic-byte, size, filename sanitization) | [admin/endpoints.py:73-112](backend/app/api/admin/endpoints.py) |
| Observability (Prometheus `/metrics`, structured logs, middleware) | [metrics.py](backend/app/core/metrics.py), [main.py](backend/app/main.py) |
| Data model + migrations (documents, users, audit_log) | [db/models.py](backend/app/db/models.py), `backend/alembic/versions/` |

> "Verified by reading" means the code is present and correct on inspection; it
> has **not** been executed end-to-end (no running stack in the audit env).

## Planned (not implemented — V2, frozen)

Academic Brain, tutoring, quizzes/flashcards, personalized learning,
recommendations, mobile app, UI redesign. Out of scope until the Broken list is
empty and the six locked questions have evidence-based "yes" answers.

---

## The six locked questions

| Question | Answer (2026-07-08) |
|---|---|
| Does `/query` work end-to-end? | **No** |
| Can documents be safely deleted? | **No** |
| Is retrieval correct? | **No** |
| Are evaluation results trustworthy? | **Unknown** |
| Can a clean clone build and run? | **No** |
| Is the repository healthy? | **No** |

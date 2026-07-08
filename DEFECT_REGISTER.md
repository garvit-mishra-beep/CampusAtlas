# Defect Register

Single source of truth for confirmed engineering defects and their verification
status. Every defect must be reproduced before it is listed, and pinned by a
regression test before it is closed. Last updated: **2026-07-09**.

Status: **Open** (reproduced, unfixed) · **Fixed (unmerged)** (fix on a branch,
regression green, awaiting PR/merge) · **Resolved** (merged to `main`).
Regression test column: ✅ exists · ⏳ harness only · ❌ none yet.

| ID   | Priority | Status            | Description                                         | Regression Test                                   | PR / Branch |
| ---- | -------- | ----------------- | --------------------------------------------------- | ------------------------------------------------- | ----------- |
| REPO | Blocker  | Fixed (unmerged)  | Application source uncommitted; clean clone empty   | clean-clone check (Sprint 6.1)                    | PR #1 `chore/canonical-codebase` |
| P0-2 | Critical | Fixed (unmerged)  | Tier filter `{"$lte": n}` not translated to Qdrant `Range`; dense search throws on every query; tier boundary unenforced | ✅ `test_p0_2_tier_filter.py` (passing) | PR #2 `fix/p0-2-tier-filter` |
| P0-1 | Critical | Open              | Hybrid retrieval casts UUID point IDs with `int()` → `ValueError` | ✅ `test_p0_1_uuid_point_id.py` (xfail guard)      | Pending (PR #3) |
| P1-2 | High     | Open              | Document delete targets `department or "default"` collection, not `campusatlas_documents`; vectors never removed | ✅ `test_p1_2_delete_collection.py` (xfail guard) | Pending (PR #4) |
| P1-1 | High     | Open              | `HybridRetriever` rebuilt per request: reranker + embedder reload and full BM25 corpus re-scan each query | ⏳ `perf_baseline.py` (no baseline captured yet)   | Sprint 8 |
| P1-3 | Medium   | Open              | Grounding is lexical (`SequenceMatcher` + word overlap), not semantic; can pass hallucinations / drop paraphrases | ❌ none yet                                        | Backlog |
| P1-4 | Low      | Open              | "Streaming" fully buffers the LLM output, then emits sentence chunks — not token streaming | ❌ none yet                                        | Backlog |
| F-1  | High     | Open              | Frontend `lib/api.ts` omits the `/api` prefix the `next.config.ts` rewrite requires, so every `api.*` call (login + entire admin portal) 404s against the Next origin; raw `fetch` sites correctly use `/api` | ❌ none yet | Pending (frontend) |

## Notes
- **P0-2 masks P0-1 at runtime:** dense search (P0-2) runs before the `int()`
  cast (P0-1), so P0-1 is unobservable end-to-end until P0-2 is merged. Order of
  fixes is therefore P0-2 → P0-1 → P1-2.
- **P1-1 confidence/score heuristic** (`0.6·retention + 0.4·source_utilization`)
  is tracked under P1-3 (trust) rather than as a separate defect.
- Reproductions and full evidence: `SPRINT_6_IMPLEMENTATION_VERIFICATION.md`.
  Current factual status: `CURRENT_STATE.md`.

# ADR-008: Cross-Encoder Reranking — Operational Contract & Boundaries

**Status:** Accepted
**Related:** `ADR-004-Hybrid-Retrieval.md` (the fused candidate set this consumes), `ADR-006-BGE-M3-Operational-Contract.md` (the provider pattern this mirrors), `05_RAG_PIPELINE.md` §3.5 (the rerank stage), `benchmarks/benchmark_report.md` (Phase 5.5 baseline)

## Context

Phase 5 produces a governed, fused, validated candidate set (RRF top-30). docs/05
§3.5 specifies a second stage — `bge-reranker-v2-m3` narrows those 30 to the
final top-5 that generation will see: the step that turns "something relevant
came back" into "the exact clause that answers the question came back." Phase 6
builds that stage.

The risk is that a second ranker, given freedom, quietly becomes a second
*retriever* — inventing candidates, re-reading the corpus, or overriding
governance to promote a "better" answer. This ADR records the boundaries that
prevent it, and the operational contract that binds the model.

## Decision

### The reranker only reorders

The reranker's input is exactly `RetrievalResult.candidates` (governed, validated).
It never queries the corpus, never adds a candidate, and never mutates a chunk.
Its output is a reordered, de-duplicated **subset** of its input. These are
enforced structurally: `HybridRerankingService` has no repository that can
retrieve chunks by content — only `RerankingRepository.load_governed` (re-validation)
and `load_document_titles` (display), both keyed by candidate ids it already holds.

### Governance is re-validated, never bypassed

After scoring/dedup/diversity, survivors are re-checked against live
`document_versions` via the **same** governed query retrieval uses
(`RetrievalRepository.load_governed`). A candidate that lost governance mid-request
is dropped (fail-safe); a candidate whose citation metadata is corrupt raises
`RerankValidationError` and fails the request closed (never falls back into serving).

### The provider seam (mirrors ADR-006)

Business logic depends on `CrossEncoderProvider`, never on `bge-reranker-v2-m3`.
`BGERerankerProvider` is the only implementation and lazily imports `FlagEmbedding`
(`FlagReranker`), so importing the package never pulls in torch. The model id comes
from `RERANKER_MODEL` (docs/03 §6); a model swap is a config change plus a `version`
bump, not a code change. `FlagEmbedding` remains the `[embedding]` optional extra —
the reranker reuses it rather than adding a second ML dependency.

Unlike embedding (a worker/ingest concern), reranking runs at **query time in the
API process**, mirroring Phase 5 query embedding: `get_reranker_provider` is a
cached DI dependency, and API tests override it with a deterministic fake so CI
never downloads weights.

### Raw scores are never exposed

The provider returns **raw logits** (`normalize=False`). `ScoreCalibrationService`
is the single consumer of raw scores; it applies a logistic squash to `[0, 1]`
plus a confidence, and only calibrated scores leave the system (brief §5). Keeping
calibration in the business layer (not the model call) makes it testable and
model-independent.

### Duplicate suppression & diversity (additions beyond docs/05)

docs/05 does not describe these; the brief adds them. They are reconciled with the
"only reorder" rule as follows:

* **Duplicate suppression** collapses only *genuine* duplicates — identical
  `content_hash`, or overlapping element spans within the **same** document version
  — keeping the highest-scored representative and recording the absorbed ids. Both
  keys are within one version, so two different documents at the same `priority_tier`
  are never collapsed: same-priority alternatives survive for conflict surfacing
  (docs/05 §3.6). Full same-priority *conflict detection* (semantic contradiction)
  remains the open decision of docs/02 §11 and is **not** implemented here.
* **Diversity** is relevance-dominant MMR (`λ=0.7` default), opt-in
  (`RERANKING_DIVERSITY_ENABLED=false`), and never drops a relevant candidate for a
  diverse-but-irrelevant one — so recall is preserved (brief §7, §23).

### Always fall back (rule #6)

If reranking is disabled, finds no candidates, or the model is unavailable /
times out / errors, `HybridRerankingService` returns the validated Hybrid ordering
unchanged, marked `reranked=false` with a `fallback_reason`. Reranking is an
enhancement; losing it degrades quality, never correctness or availability.

## Documented deviations from docs/05 / the brief

| Deviation | Resolution |
|---|---|
| Brief §20 total-rerank **<120ms**; docs/05 §7 budgets **180ms** | docs/05 is source of truth → `RERANKING_MAX_LATENCY_BUDGET_MS=180`; 120ms is aspirational. Correctness rests on timeout + fallback, not the budget. |
| Brief §20 warm <50ms / batch <100ms | GPU-class targets; a 568M cross-encoder on the default CPU deployment won't hit them. The hard guarantee is timeout → fallback. |
| Brief pipeline shows **IQUE** upstream | IQUE (docs/06, ADR-007) is documented, not implemented. Out of Phase 6 scope: the reranker consumes `RetrievalResult.query` regardless. |
| Brief §3 lists page refs/metadata *in the passage* | Passage = title + heading + content (the evidence the LLM grounds on). Page/metadata travel with the candidate for citation/validation but are not concatenated into the scoring text (dilutes relevance). |
| Brief §12 names a second "CandidateValidationService" | Named `RerankValidationService` — the retrieval phase already owns `CandidateValidationService`; one name per namespace. |

## Consequences

* The final reranked candidate list is the Phase 7 (Context Assembly) input, fully
  explainable (before/after rank, calibrated score, confidence, reason) and governed.
* `FlagEmbedding`/torch stays an optional extra; the API process only pays for it
  when `RERANKING_ENABLED`.
* Revisit if a reranker materially cheaper on CPU appears, if same-priority conflict
  detection is resolved (docs/02 §11), or if reranking moves off the request path
  (e.g. a dedicated inference service) — the `CrossEncoderProvider` seam already
  allows the last without touching business logic.

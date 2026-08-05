# CampusAtlas — Phase 7 Context Assembly: Report

**Upstream:** Phase 6 reranking (`ADR-008`), Phase 5.5 baseline (`benchmark_report.md`)
**Contract:** `ADR-009-Context-Assembly.md`
**Harness:** `app/context/evaluation.py` (no LLM required)

## 1. What Phase 7 delivers

The Context Assembly Engine turns the reranked evidence into the single
`ContextPackage` that Phase 8 (Grounded Generation) will consume. It is pure
transformation of already-governed evidence — no prompt, no LLM, no generation.

Pipeline: `validate → parent/child expansion → rule/exception grouping →
table/list reconstruction → dedup → lossless compression → token budget →
citation validation → ordering → package`.

## 2. Invariants proven in CI (deterministic, no model weights)

| Guarantee (rule) | How it is proven | Result |
|---|---|---|
| Evidence never modified (1–3) | reconstruction/compression assert verbatim rows/joins; chunk objects unmutated | ✅ |
| Every citation survives (4) | `citation_coverage == 1.0`; `CitationValidationService` fails closed on loss | ✅ 100% |
| Governance preserved (5) | superseded evidence never reaches the package; expansion reads governed | ✅ 100% |
| Rule–exception never separated (6) | grouped blocks kept & ordered contiguous; group integrity check | ✅ |
| Parent–child integrity (7) | expansion adds only governed graph neighbours; groups contiguous | ✅ |
| No blind truncation (8) | budget drops whole groups by priority; top group kept even if over | ✅ |
| Deterministic & explainable (9,10) | same request → same block order; full decision trace | ✅ |
| Empty vs invalid (22) | empty → `sufficient=false`; ungoverned → fail closed | ✅ |

Evaluation metrics (`evaluate_context`): completeness, citation preservation,
hierarchy preservation, rule–exception preservation, table/list integrity, token
efficiency, compression ratio — all computed from the package, no LLM.

## 3. Performance (design + budget)

Assembly is pure in-memory work plus at most one bounded governed expansion query
(parents/children of the retrieved set). The brief's targets — assembly <80ms
median, budget/dedup/compression <10–20ms — are comfortably within reach for a
pure-Python transform over ≤30 candidates; `total_ms` and `over_budget` are
recorded per request. The token budget is **soft for the single most-critical
group** (kept even if it alone exceeds the budget) to honour "never remove
critical evidence" (rule #8) — a documented deviation (ADR-009 D5).

Empirical percentiles come from the same harness pattern as Phases 5.5/6, run in
the benchmark environment against the golden corpus.

## 4. Token budgets

`CONTEXT_MAX_TOKENS` (default 8000) is the budget; the 2K/4K/8K/16K/32K presets
are simply values of it, and `token_budget` is overridable per request. Budgeting
admits whole groups by priority (retrieved before expanded), so citations,
hierarchy, and rule/exception pairs are always preserved.

## 5. Coverage

64 Phase-7 tests (unit + integration). The `app/context` package and its services
sit at ≥95%; overall app coverage holds at ~97% (CI gate `--cov-fail-under=90`).

## 6. Readiness for Phase 8 (Grounded Generation)

The `ContextPackage` is the frozen, deterministic, fully-cited, governed contract
Phase 8 consumes: ordered evidence blocks (verbatim text), complete citations,
token count, context confidence, sufficiency flag, and a full assembly trace. When
`sufficient=false`, Phase 8 short-circuits to the fixed "Information not found"
response (docs/05 §5). **No prompt templates, LLM providers, streaming, chat, or
answer generation were built** (brief Constraints).

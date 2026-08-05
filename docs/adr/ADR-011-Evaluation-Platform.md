# ADR-011: AI Evaluation Platform — Composition, Determinism & Gates

**Status:** Accepted
**Related:** every prior ADR (the platform measures their output), `benchmarks/*` (the per-phase reports this generalizes)

## Context

Phases 1–8 each shipped a stage evaluator (`retrieval/reranking/context/generation
.evaluation`) and Phase 5.5 shipped a benchmark harness. Phase 9 turns these into a
single, continuous, gated **evaluation platform**: one versioned golden dataset, a
runner over the whole pipeline, aggregate + regression + quality-gate engines,
persisted immutable reports, and observability exports. It adds no AI capability.

The governing constraints: evaluation must be **deterministic**, **reproducible**,
**provider-independent**, and must produce the **definitive release gate** — with
governance failures, hallucinations, and citation errors failing the run
unconditionally (rules #5–#7, #10).

## Decision

### Compose, don't duplicate

The aggregator reuses the shipped metric primitives; the runner drives the real
services (`HybridRetrieval → Reranking → ContextAssembly → Chat`). Adding a metric
to a stage evaluator automatically flows into the platform.

### Deterministic, provider-independent scoring (no LLM judge)

All metrics are computed from pipeline artifacts and deterministic functions —
never an LLM judge, which would break determinism and provider independence (D4).
Hallucination and citation accuracy come from the Phase 8 grounding/citation
validators; readability/simplification use length + token-overlap proxies.

### Reproducible, versioned, tamper-evident

Datasets carry a SHA-256 checksum (poisoning guard); reports carry a content hash;
runs are stored **append-only** (`evaluation_runs`, migration 0007) — never
updated. The same dataset + corpus + seed yields the same report.

### Regression + gates

A run compares against the most recent prior run of the same `build_label`,
direction-aware and tolerant; any metric worsening beyond tolerance is a
regression. The quality gate fails on governance < 100%, hallucination > 0%,
citation < 100%, or any regression — the definitive gate for a release.

### Scale by design

The runner gives each case its own session, bounds concurrency with a semaphore,
and is resumable (skip done ids). Stateless-per-case means it distributes across
workers without architectural change; the distributed *runtime* is infrastructure
(out of scope, D5).

## Documented deviations

| # | Deviation | Resolution |
|---|---|---|
| D1 | "5,000 manually-verified questions" | A deterministic **generator** (scales past 5,000) + **versioned/checksummed JSON ingest** for a curated hand-verified set (a data deliverable). |
| D2 | Prometheus/Grafana/OTel, but no dashboards/infra | Pure **format exporters** (Prometheus exposition + OTel spans); the deployment is infrastructure, out of scope. |
| D3 | "Statistical significance" | Deterministic **threshold-based** regression (direction-aware per-metric tolerance). Full hypothesis testing deferred. |
| D4 | Answer/language/readability quality | **Deterministic proxies** (grounding pass + expected-citation match, numeric preservation, readability index). Semantic-judge scoring deferred (would break determinism/provider-independence). |
| D5 | Distributed execution | Runner is stateless-per-case + bounded-concurrency + resumable — supports distribution; the runtime is infra. |
| D6 | Persistence | New `evaluation_runs` table (migration 0007), append-only. |

## Consequences

* Every future change is measurable against one gate; a regression or governance
  leak fails the build automatically.
* Reports are both machine-readable (with hash) and human-readable, versioned by
  dataset + run id.
* Revisit to add a semantic (NLI) grounder, true statistical significance, or a
  real distributed runtime (Phase 10 observability/operations).

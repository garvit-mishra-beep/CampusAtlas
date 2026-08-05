"""AI Evaluation Platform (Phase 9).

Adds no AI capability — it measures, audits, and continuously verifies the whole
Phase 1–8 pipeline. It composes the per-stage evaluators already shipped
(`app.retrieval.evaluation`, `app.reranking.evaluation`, `app.context.evaluation`,
`app.generation.evaluation`) into a versioned, persisted, regression-gated
platform.

Layering:

* `types`          — domain vocabulary (golden cases, reports, deltas, gates).
* `errors`         — evaluation failures (governance failure fails the run).
* `golden`         — versioned, checksummed dataset: generate / load / validate.
* `readability`    — deterministic simplification/readability proxies (pure).
* `aggregator`     — per-case results → aggregate `EvaluationReport` (composes
                     the stage evaluators).
* `runner`         — executes the pipeline over cases (bounded concurrency,
                     resumable, scope-selectable).
* `regression`     — current vs baseline comparison (direction-aware, tolerant).
* `gates`          — the non-negotiable quality gates (governance/hallucination/
                     citation/regression).
* `reporting`      — machine-readable + human-readable versioned reports.
* `observability`  — Prometheus / OpenTelemetry exposition (pure; no server).
"""

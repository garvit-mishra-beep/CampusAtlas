"""Production observability (Phase 10) — adds NO AI capability.

Makes the whole Phase 1–8 pipeline observable without changing it (rule #10):
stage metrics already flow on the `app.metrics` logger, so a logging handler
(`ingest`) harvests them into an in-memory registry and synthesises trace spans —
zero edits to the pipeline. The rest is request-scoped tracing, health, alerting,
cost, profiling, and standards-compliant exporters (Prometheus / OpenTelemetry /
JSON / CSV).

Layering:

* `context`    — trace id + anonymised actor/tenant correlation.
* `registry`   — in-memory counters / gauges / histograms (O(1), bounded).
* `exporters`  — Prometheus text, JSON, CSV, OpenTelemetry.
* `tracing`    — spans + a bounded trace collector.
* `ingest`     — harvests `app.metrics` records → registry + spans (non-invasive).
* `health`     — liveness / readiness / startup checks.
* `alerts`     — threshold rules → firing alerts with severity.
* `cost`       — token/cost accounting from the metric counters.
* `profiling`  — slowest endpoints / SQL / providers.
"""

# ADR-012: Production Observability — Non-Invasive Instrumentation

**Status:** Accepted
**Related:** ADR-002 (async-first), every stage ADR (the pipeline this observes), Phase 1 logging/middleware

## Context

Phase 10 makes the Phase 1–8 pipeline observable in production — metrics, traces,
logs, health, alerts, cost, profiling — with a hard constraint: **do not change
the AI pipeline** (rule #10), and stay low-overhead (brief §15). Every production
incident must be diagnosable from logs, metrics, and traces without reproducing it.

## Decision

### Harvest, don't instrument (rule #2, #10)

Every stage already emits a structured record on the `app.metrics` logger
(`record_*_metrics`). A logging handler (`ObservabilityLogHandler`) reads those
records and updates an in-memory `MetricsRegistry` **and** synthesises a trace
span — so every stage emits metrics and a span with **zero edits to the pipeline**.
Field mapping is generic (`*_ms` → histogram, token/count → counter, else gauge),
so a new stage metric flows in automatically.

### Correlation (rule #1)

The request middleware assigns a request id and a trace id (honouring inbound
headers), binds them to contextvars, and echoes them on the response. Every log
line carries both, plus an **anonymised** actor hash and tenant — the raw user id,
documents, and prompts never touch a log (brief §4, rule #4). The middleware opens
the root span and records API metrics in-memory (O(1), non-blocking).

### Standards-compliant, provider-independent exporters (rule #6, #8)

The registry renders to Prometheus text, JSON, CSV, and OpenTelemetry-shaped dicts.
Traces export as OTel spans. No client library, no server, no agent — just the wire
formats. Health probes follow the Kubernetes liveness/readiness/startup shape.

### Alerts, cost, profiling

Deterministic threshold rules over the registry snapshot produce firing alerts with
severity (governance/hallucination/citation failures fire the instant they are
non-zero). Cost is derived from the token counters × configurable prices. Profiling
surfaces the slowest endpoints/stages from the latency histograms and the slowest
SQL from a bounded ring (captured via a SQLAlchemy event — duration only, no bound
parameters).

### Access & immutability (brief §16)

The rich observability APIs (`/api/v1/observability/*`) are **admin-only**. The
Prometheus `/metrics` scrape endpoint is unauthenticated by convention (meant for
an internal scraper on a restricted network). Audit records and evaluation runs
remain append-only (Phase 2 / Phase 9), satisfying immutable audit (rule #5).

## Documented deviations

| # | Deviation | Resolution |
|---|---|---|
| D1 | Brief §5 health paths vs existing `/health`,`/ready` | Added `/health/live`,`/health/ready`,`/health/startup`,`/metrics`; kept `/health`,`/ready` as backward-compatible aliases. |
| D2 | No tracing/metrics SDK dependency | In-process registry + collector; **wire-format** exporters only (Prometheus/OTel/JSON/CSV). No Prometheus server, Grafana, or OTel collector (out of scope). |
| D3 | Infra metrics (CPU/memory/disk, §3) | Provided from what's reachable without new deps (queue depth, dependency health); CPU/mem/disk require `psutil` and are added when present — otherwise omitted (documented). |
| D4 | `/metrics` unauthenticated | Standard Prometheus scrape convention; network-restricted in deployment. The privileged views are admin-gated. |

## Consequences

* Observability adds no AI capability and does not alter the pipeline; toggled by
  `OBSERVABILITY_ENABLED`.
* A failure in the observability path is swallowed — it can never break a request.
* Revisit for `psutil`-based host metrics, real OTel/Prometheus export pipelines,
  and dashboards (Phase 11 infrastructure).

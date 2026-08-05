# ADR-014: Operations & Administration Platform

**Status:** Accepted
**Related:** ADR-011 (evaluation), ADR-012 (observability), ADR-013 (infra), Phase 2 governance/audit

## Context

Phase 12 gives administrators a secure API layer to operate CampusAtlas —
corpus/governance, evaluation, models, prompts, dictionary, feedback, analytics,
audit, and system — **without touching the database, SSH, Docker, or source code**.
It orchestrates the frozen Phase 1–11 platform; it must never bypass governance
(rule #1), never change the AI pipeline (rule #7), and audit every action (rule #2).

## Decision

### Orchestrate, never bypass

Corpus/governance operations go through the existing `VersionService`, which
already enforces lifecycle legality and writes the governance audit trail — the
admin layer adds an admin-audit record on top, never a direct DB mutation
(rule #4). Evaluation reuses the Phase 9 platform; analytics/system read the
Phase 10 observability registry, health, and alerts.

### Audit everything, immutably (rule #2)

A new append-only `admin_action_log` captures who / when / what / previous / new
state / reason / request id / trace id for every administrative action — separate
from the document-scoped governance `audit_log` (whose enum is frozen). Feedback,
prompt versions, and dictionary versions are also append-only.

### Versioned, immutable content (rule #5)

Prompt and dictionary changes create **new immutable versions**; "activate"/
"rollback" flip a single active pointer, never rewrite a version. Each version
carries a content checksum.

### Governance-preserving corpus ops

Reindex enqueues the existing worker job; lifecycle transitions call
`VersionService` (publish/replace/retire) which guarantees the one-active-version
invariant. Nothing here can create an inconsistent document state.

## Documented deviations

| # | Deviation | Resolution |
|---|---|---|
| D1 | Model-switch / prompt-activate "no code changes" | The frozen generation pipeline uses the code prompt + env-configured providers. Wiring a runtime store into it would change the frozen pipeline (rule #7). So the admin platform ships the **management surface** (versioned immutable prompt/dictionary stores, model view + health/latency/usage, audited activate/rollback); a provider switch is a validated config+restart (Phase 11). Runtime wiring is deferred to a future pipeline-change phase. |
| D2 | Scheduling | The schedule **store + CRUD** is implemented (brief: "scheduling only, no UI"); execution is driven by an external scheduler / ARQ cron invoking the corresponding admin operation. |
| D3 | Admin audit | New `admin_action_log` table (the governance `audit_log` enum can't represent admin ops without altering a frozen enum). |
| D4 | Analytics/system data | Sourced from Phase 10 observability + DB counts; no new metrics computation (rule #7). |

## Consequences

* Administrators operate the platform entirely through authenticated, admin-only,
  audited APIs (`/api/v1/admin/*`).
* The AI pipeline is unchanged; governance is never bypassed; every action is
  reversible where feasible (versioned content, reversible lifecycle) and audited.
* Revisit to wire active prompt/model selections into the runtime pipeline and to
  add an in-process schedule executor (both future pipeline/worker changes).

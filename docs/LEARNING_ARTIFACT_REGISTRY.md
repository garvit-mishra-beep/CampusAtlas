# Learning Artifact Registry — CampusAtlas Academic Brain (Milestone 2, Increment 2)

**Status:** Core implemented & gated (ruff / black / mypy / pytest green; `app/learning` coverage 98%).
**Module:** `backend/app/learning/registry_*.py`, `backend/app/models/learning.py`,
migration `0010_learning_artifacts`.
**Contract:** [ADR-016](adr/ADR-016-Learning-Artifact-Registry.md); model in
[ARTIFACT_MODEL.md](ARTIFACT_MODEL.md); lifecycle in [ARTIFACT_LIFECYCLE.md](ARTIFACT_LIFECYCLE.md);
HTTP in [ARTIFACT_API_SPEC.md](ARTIFACT_API_SPEC.md).

## Why it exists

Every learning engine — Quiz, Flashcard, Practice, Assessment, Revision, Study Planner — produces
artifacts that must be versioned, deduplicated, governed, evaluated, cached, and observable. Without a
shared registry, each engine would reimplement all of that (inconsistently). The registry is the
**single source of truth** so no future engine implements its own persistence, versioning, lifecycle,
governance, evaluation, or caching. Engines call the **service**, not the tables.

It **reuses** the existing platform and modifies none of it: the document-governance `LifecycleStatus`
(for inheritance), the `app.metrics` observability logger, and the DB mixins. It adds only the
`app/learning` package and two tables.

## Responsibilities

| Concern | How |
|---|---|
| **Versioning** | Deterministic: `version = hash(type, corpus_version, prompt_version, generator_version, content_hash)`. Same context+prompt+corpus+params+content → same version; different evidence → new version. |
| **Deduplication** | `(logical_key, version)` is unique; an identical register returns the existing artifact (`deduplicated=True`), never a second row. |
| **Persistence** | `learning_artifacts` + append-only `learning_artifact_events`, via `LearningArtifactRepository` (no service touches tables directly). |
| **Lifecycle** | Draft → Validated → Published → Archived/Deprecated/Superseded → Deleted; only legal transitions are expressible; each is audited as an event. |
| **Governance** | Inherited from source `document_versions`: if any source version leaves `active`, the artifact is invalidated. Never served from retired content. |
| **Evaluation** | `validate()` attaches an evaluation id/result/version and derives validity (evaluation is never bypassed). |
| **Caching** | Deterministic cache keys embedding corpus/prompt/evaluation versions, TTL, manual + version-based invalidation — the cache cannot serve stale artifacts. |
| **Observability** | Every action emits a structured `app.metrics` record (latency, dedup, cache, lifecycle, evaluation) harvested by the Phase-10 platform. |
| **Reproducibility** | Content-hash identity → the same request against the same corpus yields the same version. |
| **Lookup** | By id, by logical key (version history), and filtered/paginated/sorted listing. |

## Service API (what engines call)

`LearningArtifactRegistry(session, cache=…)`:

- `register(RegisterInput) -> RegisterResult` — version + dedup + persist + audit + metrics.
- `get(id)`, `list_artifacts(filter, limit, offset, sort_by, descending)`, `versions(logical_key)`,
  `events(id)`.
- `transition(id, to_state, actor_id, reason)` — legal-only, audited.
- `validate(id, evaluation_id, evaluation_result, quality_passed, …)` — evaluation + governance →
  status; promotes Draft→Validated when valid.
- `reconcile_governance(id)` — re-checks source-version activeness and invalidates if needed.

## What's deferred (next sub-increment, honestly not faked)

- The **HTTP API** (`POST/GET /learn/artifacts…`) — thin wrappers over the service, specified in
  ARTIFACT_API_SPEC.md.
- **Redis-backed cache** implementing the same tiny interface as the in-memory default.
- **Alembic upgrade verification** against Postgres (the file is written and lint/type-clean; the
  test suite exercises the schema via `create_all`).

# ADR-016: Learning Artifact Registry

**Status:** Accepted (core landed; HTTP API to follow)
**Related:** ADR-014 (admin/governance), ADR-015 (Learning Intelligence Engine), Phase 2 governance,
Phase 9 evaluation, Phase 10 observability.

## Context

Milestone 2 adds several learning engines (Quiz built; Flashcard, Practice, Assessment, Revision,
Study Planner to come). Each produces artifacts that must be versioned, deduplicated, governed,
evaluated, cached, and observable. If every engine owned its own persistence and rules, those rules
would drift and the trust guarantees would fragment.

The milestone brief assumed a "versioned QuizArtifact model" existed from Increment 1. **Audit
finding:** Increment 1's `QuizArtifact` is a domain *dataclass*, not a persisted model. That is fine —
the registry is precisely the persistence layer it plugs into.

## Decision

### D1 — A single shared registry; engines never persist their own

There is one `LearningArtifactRegistry` and one artifact schema. Every engine registers its output
through the service. No engine implements its own persistence, versioning, lifecycle, governance,
evaluation, or caching. This is what keeps the trust properties uniform across artifact types.

### D2 — Deterministic versioning is mandatory

`version = hash(artifact_type, corpus_version, prompt_version, generator_version, content_hash)`.
Identical context + prompt + corpus + parameters + content produce the **same** version; any change to
the evidence produces a **new** version. This is the foundation for deduplication, caching, reproducible
regression testing, and a queryable version history. It is not optional — non-deterministic ids would
defeat all four.

### D3 — Governance is inherited from the source corpus, enforced registry-side

Artifacts anchor to `source_document_version_ids`. Validity is derived (in `validate()` /
`reconcile_governance()`) by reading the live document-version `LifecycleStatus`. If a source leaves
`active`, the artifact is invalidated. Governance flows one way — corpus → artifact — and is enforced
**in the registry**, never by modifying the frozen `VersionService`. Rule: never serve an artifact
built from retired academic content.

### D4 — Caching that cannot go stale

Cache keys embed corpus/prompt/evaluation versions, so bumping any of them changes the key and the old
entry is simply never read. Plus TTL and manual/prefix invalidation. Correctness over hit-rate.

### D5 — Extend only; reuse the platform

Adds `app/learning` + two tables. Reuses the governance lifecycle enum, the `app.metrics` observability
logger, the DB mixins, and (via `validate()`) the evaluation platform. Modifies none of them.

## Consequences

* Trust (grounding, citations), reproducibility, governance, evaluation, and observability are uniform
  for every current and future learning artifact.
* Retiring a source document automatically invalidates its derived quizzes/flashcards on reconciliation
  — no engine-specific plumbing.
* The remaining engines become thin: generate → register → the registry handles the rest.
* Revisit: a Redis-backed cache and an in-process governance-reconciliation sweep on corpus changes
  (via the existing jobs surface).

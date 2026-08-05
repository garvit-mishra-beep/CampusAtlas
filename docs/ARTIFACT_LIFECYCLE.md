# Learning Artifact — Lifecycle & Governance

**Source:** `backend/app/learning/registry_types.py` (`LIFECYCLE_TRANSITIONS`, `can_transition`) and
`registry_service.py`.

## Lifecycle states

`draft → validated → published → { archived | deprecated | superseded } → deleted`

| State | Meaning |
|---|---|
| **draft** | freshly registered; not yet evaluated |
| **validated** | passed evaluation + governance; usable |
| **published** | promoted for learner delivery |
| **archived** | retained for the record, not delivered |
| **deprecated** | discouraged; a newer version is preferred |
| **superseded** | replaced by a newer version of the same `logical_key` |
| **deleted** | terminal; soft-removed |

## Legal transitions

```
draft      → validated | deleted
validated  → published | archived | superseded | deleted
published  → archived | deprecated | superseded
archived   → deleted
deprecated → archived | deleted
superseded → archived
deleted     (terminal)
```

The registry **cannot express an illegal transition** — `transition()` rejects any move not in this
map (`IllegalLifecycleTransition`), so an artifact can never jump, e.g., draft→published. Every legal
transition writes an append-only `learning_artifact_events` row (from/to/action/actor/reason).

## Status axis (health)

Separate from lifecycle: `pending → valid | invalid`. Set by `validate()` (evaluation + governance)
and by `reconcile_governance()`.

## Governance inheritance (the core guarantee)

An artifact **inherits governance from its source corpus**. `source_document_version_ids` anchors it
to the exact document versions it was built from. On `validate()` and `reconcile_governance()`, the
registry checks every source version's `LifecycleStatus`:

- **All `active`** → governance passes.
- **Any `superseded` / `retired` / missing** → the artifact's `status` becomes `invalid`, and a
  `governance_invalidate` event is recorded.

This enforces the non-negotiable rule: **never serve an artifact built from retired academic content.**
Because `reconcile_governance()` reads the live `document_versions` lifecycle, retiring a source
document propagates to its derived quizzes/flashcards without any change to the frozen `VersionService`
— governance flows one way, from corpus to artifact.

## Evaluation is never bypassed

An artifact only becomes `valid` through `validate()`, which requires both a passing evaluation
(`quality_passed`) **and** governance. A failing evaluation marks it `invalid` and leaves it in
`draft` (never promoted).

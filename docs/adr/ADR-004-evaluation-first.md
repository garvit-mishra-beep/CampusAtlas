# ADR-004 — Evaluation is a production feature

**Status:** Accepted

## Context

Under [ADR-001](ADR-001-retrieval-first.md), every improvement must be provable
and no regression accepted without evidence. Treating evaluation as an
occasional research exercise would let quality drift silently — unacceptable for
a system whose whole value is trust.

## Decision

Evaluation is part of the product, not a side activity:

- A **golden set** of representative questions with expected sources/answers.
- **Runners** for retrieval, answer, grounding, citation, governance, and
  unknown-question behavior (`backend/evaluation/`).
- **Quality gates** in CI that fail the build when metrics fall below the
  canonical baseline.
- Every architectural change is measured against the baseline before merge
  (see `CONTRIBUTING.md`).

## Consequences

- Retrieval/generation PRs must run evaluation and show no regression; this is a
  merge gate, not a courtesy.
- There must be exactly **one authoritative golden set**. The current repo has
  several divergent versions (`REAL_GOLDEN_SET*`, `_V2/_V3/_V4`, `_CLEAN`,
  `_DOC`); consolidating to one canonical baseline and removing the rest is a
  planned stabilization task (Sprint 9). Until then, evaluation trustworthiness
  is "unknown" in `CURRENT_STATE.md`.
- Baselines are versioned artifacts: `CI_BASELINE.md` for CI, and a recorded
  evaluation baseline for metrics.
- Evaluation cannot meaningfully run end-to-end until the P0 retrieval defects
  are fixed, so first authoritative metrics come after Sprints 7–8.

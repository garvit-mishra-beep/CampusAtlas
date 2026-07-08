# CampusAtlas V1 — Scope Freeze

V1 is the **Administrative Brain**: trustworthy, grounded answers to university
policy and administrative questions, with evidence. Scope is frozen while V1 is
stabilized. Anything not listed under "In scope" is **out** until the six
stabilization questions are answered (see `CURRENT_STATE.md`).

## In scope (V1)

- Grounded Q&A over official institutional documents (retrieval-first).
- Admin document lifecycle: upload, validate, ingest, re-index, delete.
- Tier- and department-scoped access enforced server-side.
- Citations and a "not found in the knowledge base" fallback over invention.
- Evaluation harness + quality gates as a production feature.
- Observability: metrics, structured logs, health checks.

## Out of scope (V1) — do not build

- ❌ Academic Brain (tutoring / educational reasoning)
- ❌ Flashcards
- ❌ Quiz generation
- ❌ Assignment solving
- ❌ Study planner / revision assistance
- ❌ Personalized learning & recommendations
- ❌ GPA prediction
- ❌ Curriculum mapping
- ❌ Mobile app
- ❌ UI redesign / net-new UI features
- ❌ Additional models / providers beyond what V1 requires

## Why freeze

Stabilizing correctness (retrieval, deletion, grounding), trustworthy
evaluation, and a healthy repository must come before new capability. New
features on an unstable core multiply risk and dilute review focus. These items
are deferred to V2, not cancelled — see `docs/adr/` for the architectural
rationale that keeps the V1 core extensible toward them.

## Changing this document

Scope changes require a PR that (a) states the reason, (b) confirms the V1
stabilization questions in `CURRENT_STATE.md` are all "yes", and (c) is approved
as a deliberate scope decision — not slipped in with a feature.

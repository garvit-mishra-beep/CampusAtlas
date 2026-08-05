# ADR-015: Learning Intelligence Engine (Milestone 2)

**Status:** Accepted (Quiz Engine core landed; remaining engines to follow)
**Related:** ADR-011 (evaluation), ADR-012 (observability), ADR-014 (admin), Phase 8 generation

## Context

Milestone 2 turns grounded academic knowledge into learning artifacts (quizzes, flashcards,
practice, assessment). The milestone brief assumed a completed "Milestone 1 Academic Brain" —
a Concept Engine, Concept Graph API, Academic Retrieval, and Concept APIs.

**Audit finding (per the milestone's FIRST RULE):** none of that exists in this repository. A
`KnowledgeGraphEdge` table and `EvidenceGraphService` exist, but only as an internal retrieval
enhancement — there is no Concept Engine, no concept API, and no academic-specific retrieval. What
exists is a mature general-purpose RAG platform (retrieval, rerank, context assembly, grounded
generation, grounding + citation verification, evaluation, observability).

## Decision

### D1 — Consume the existing retrieval pipeline, not a Concept Engine

The Learning Intelligence Engine builds directly on `ContextAssemblyService` (retrieval → rerank →
context) and `GenerationService`. It does not fabricate a Concept Engine. Concept-graph-derived
metadata (concept_id, prerequisites, related concepts) is modelled as **optional** and left empty
until a concept API exists. (User-approved: "reuse existing retrieval.")

### D2 — Deterministic grounding gate; the LLM never certifies its own question

Every generated question passes a **deterministic** validation gate before it can exist as a value:
citations must resolve and be in range, MCQ options/answer must be consistent, and the explanation
must overlap the cited evidence above a threshold. Rejected questions are counted, never padded or
fabricated. The existing `GroundingValidatorService` is applied additionally in the orchestrator
path. This preserves the platform's core promise (no hallucinated content) for study material.

### D3 — Artifacts are versioned and reproducible

Quizzes/flashcards/practice sets are **content-hashed, versioned artifacts**, not ephemeral
responses (adopting the reviewer's improvement). Same request + same corpus → same version. This
buys caching, quality review, analytics, and regression testing.

### D4 — Extend only; never modify frozen platforms

Per the CONSTRAINTS, the engine adds a new `app/learning` package and (later) new `/learn/*` APIs and
an artifact-store table. It does not touch the RAG, grounding, citation, observability, evaluation,
or auth systems — it composes them.

### D5 — Incremental, gated delivery

Milestone 2 ships in verified sub-increments (Quiz Engine core → orchestrator + store + API →
Flashcards → Practice → Assessment), each green on ruff/black/mypy/pytest with ≥95% module coverage,
rather than one unverified drop.

### D6 — Orchestration composes; it owns coordination, not new capability (Increment 3)

The Quiz Orchestrator (`QuizOrchestratorService`) wires the pipeline
(retrieval → generation → validation → registry → evaluation → observability). Two decisions worth
recording, neither a new architectural pattern (so no new ADR):

* **The retriever is an injectable seam.** `EvidenceRetriever` (default `ContextEvidenceRetriever`)
  wraps `ContextAssemblyService` and adapts its `ContextPackage` into a small `QuizEvidence` value.
  This keeps the orchestrator testable without the ML stack (real retrieval needs pgvector) and keeps
  it decoupled from `ContextPackage` internals — without modifying retrieval.
* **Deterministic refusal over degraded output.** When no evidence is retrieved, or no generated
  question survives validation after one retry, the orchestrator returns a deterministic refusal and
  persists nothing. No unsupported quiz can reach the client — the core trust guarantee, enforced at
  the orchestration layer too.

## Consequences

* Study material is grounded and cited to governed sources, or it is rejected — the trust guarantee
  extends to quizzes and flashcards.
* The engine is decoupled from the (absent) concept graph; when a concept API lands, metadata
  enriches without reshaping the artifacts.
* The Quiz Engine now functions **end-to-end** (`POST /learn/quiz` → grounded, cited, validated,
  evaluated, versioned, governed, observable artifact; `GET /learn/quizzes/{id}` with governance
  enforcement) — the first complete learning workflow in CampusAtlas.
* The "Concept Engine" parts of the original brief (concept-aware difficulty, prerequisite-driven
  practice paths) remain **backend work that must be built first**, and are out of Milestone 2's
  scope until then.

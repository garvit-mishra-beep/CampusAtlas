# Quiz Engine — CampusAtlas Learning Intelligence Engine (Milestone 2)

**Status:** Core implemented & gated (ruff / black / mypy / pytest green; module coverage 96%).
**Module:** `backend/app/learning/`
**Contract:** [ADR-015](adr/ADR-015-Learning-Intelligence-Engine.md), API in
`docs/frontend/ATLAS_LEARN_BACKEND_API_SPEC.md`.

## What it does

Turns governed academic evidence into exam-quality questions that are **grounded, cited, and
reproducible**. It reuses the existing retrieval + generation platform — it does **not** modify the
RAG, grounding, citation, observability, or evaluation systems, and it does not depend on a "Concept
Engine" (none exists in this repository — audited; see ADR-015).

## Pipeline

```
QuizRequest (topic, count, types, difficulty, language, institution_id)
   → ContextAssemblyService.build()        # REUSED: retrieval → rerank → context package
   → build_quiz_prompt(block_texts, req)   # evidence-only, cite-with-[n], JSON-schema prompt
   → GenerationService.generate()          # REUSED: the single LLM call
   → parse_quiz_questions(text)            # tolerant JSON → typed ParsedQuestion[]
   → validate_question(q, block_texts)     # DETERMINISTIC grounding + citation gate (drops bad)
   → build_quiz_question / assemble_artifact  # versioned, reproducible QuizArtifact
```

The **brain** — prompt, parser, validation, assembly — is pure and fully unit-tested. The
orchestration (retrieval wiring, persistence, API) is the next gated sub-increment.

## Grounding & anti-hallucination guarantees

A generated question survives **only if all of** these hold (`quiz_validation.py`):

1. **Citations present & in range** — every `[n]` marker resolves to a real evidence block; a
   fabricated/out-of-range marker rejects the question (`fabricated_citation` / `missing_citation`).
2. **MCQ integrity** — ≥2 options and the correct answer is one of them (`answer_not_in_options`,
   `too_few_options`).
3. **Explanation grounded in cited evidence** — deterministic token overlap between the explanation
   and the cited blocks ≥ threshold (default 0.5), else `insufficient_grounding`.

The gate is **deterministic** — the LLM never certifies its own question. The full
`GroundingValidatorService` is additionally applied in the orchestrator path. Rejected questions are
counted (`rejected_count`), never padded; if nothing survives, the artifact is `refused` with a
reason (the "not in the university record" study case).

## Learning metadata (per question)

`topic`, `difficulty`, `bloom` (Bloom taxonomy), `estimated_seconds` (deterministic from Bloom +
type), `grounding_score`, `citation_ids`, `learning_objective`. Concept-graph fields (`concept_id`,
`prerequisites`, `related_concepts`) are present but optional — they populate once a concept API
exists, without changing the shape.

## Reproducibility

Question ids and the artifact `version` are content hashes of the request + questions, so the same
request against the same corpus yields the same version. This is what makes quizzes cacheable,
reviewable, and regression-testable as versioned artifacts (per the artifact-store design).

## Question types

`multiple_choice`, `true_false`, `fill_blank`, `short_answer`, `long_answer`, `numerical`,
`assertion_reason` — all representable; MCQ carries the strictest structural validation.

## Deferred to the next sub-increments (not faked)

- **Orchestrator wiring** to `ContextAssemblyService` + `GenerationService` (needs the retrieval
  domain request constructors + integration tests).
- **Versioned artifact store** (SQLAlchemy model + migration) and **APIs** (`POST /learn/quiz`,
  `GET /learn/questions/{id}`).
- **Observability metrics** (generation latency, rejection rate, grounding, Bloom/difficulty
  distribution) via the existing `app.metrics` logger.
- **Evaluation benchmark** (quiz correctness / citation validity) via the Phase 9 platform.
- The other engines: **Flashcard, Practice, Assessment**.

# Quiz Orchestrator — CampusAtlas Academic Brain (Milestone 2, Increment 3)

**Status:** Implemented & gated (ruff / black / mypy / pytest green; `app/learning` coverage 98%;
46 tests). **Module:** `backend/app/learning/quiz_orchestrator.py` (+ `quiz_evidence.py`,
`quiz_payload.py`, `orchestrator_metrics.py`). **API:** `backend/app/api/v1/learn.py`.
**Related:** [QUIZ_PIPELINE.md](QUIZ_PIPELINE.md), [QUIZ_API.md](QUIZ_API.md),
[QUIZ_SEQUENCE_DIAGRAM.md](QUIZ_SEQUENCE_DIAGRAM.md), [ADR-015](adr/ADR-015-Learning-Intelligence-Engine.md).

## What it is

`QuizOrchestratorService` is the **first complete learning workflow** in CampusAtlas. It turns a
student request into a grounded, cited, validated, evaluated, versioned, governed, observable quiz
artifact — by **orchestrating existing components**, adding no new persistence and weakening no trust
guarantee. All business logic lives here; the API is a thin delegate.

## What it reuses (never modifies)

| Stage | Reused component |
|---|---|
| Retrieval → context | `ContextAssemblyService` (via an injectable `EvidenceRetriever`) |
| Prompt | Increment-1 `build_quiz_prompt` |
| Generation | `GenerationService` |
| Parse / validate / build | Increment-1 `parse_quiz_questions`, `validate_question`, `assemble_artifact` |
| Persist / version / dedup / lifecycle / governance / evaluation / cache | Increment-2 `LearningArtifactRegistry` |
| Observability | `app.metrics` logger pattern |

The retriever is injectable so the orchestrator is testable without the ML stack; the default
`ContextEvidenceRetriever` runs the real retrieval → rerank → context pipeline unchanged.

## Responsibilities (and the guarantees they uphold)

- **Coordinate retrieval / assemble context** — never bypassed; **no evidence → no quiz** (deterministic
  refusal `refused_no_evidence`).
- **Generate + validate** — every question must pass grounding + citation + MCQ + explanation
  validation **and** duplicate detection. Rejected questions are counted (grounding/citation/duplicate
  failures), never padded. If nothing survives, retry once (platform `max_retries`), then return a
  deterministic `refused_all_rejected` — **never a degraded quiz.** No unsupported question can reach
  the client.
- **Persist** — every successful quiz is registered (versioned, deduplicated) in the registry; the
  registry is never bypassed.
- **Evaluate** — every fresh quiz auto-registers an evaluation (id, grounding score, citation coverage,
  validation status → `valid`/`invalid`, latency, artifact version). Evaluation is never bypassed.
- **Govern** — validity inherits from the source corpus (via the registry); a quiz whose source
  version is retired is invalidated and refused on read.
- **Observe** — one structured `app.metrics` record per run with stage latencies (retrieval,
  generation, validation, registry, evaluation, total) and counts (generated, rejected, grounding /
  citation / duplicate failures, deduplicated, artifact version).
- **Cache** — an identical request against the same corpus is served from the registry cache, skipping
  generation entirely; the cache key embeds corpus/prompt/evaluation versions so it can never serve
  stale.

## Determinism & reproducibility

Same request + same corpus → same evidence → same `corpus_version` → same artifact `version`. Question
ids and the artifact version are content hashes (Increment 1/2), so a quiz is reproducible, cacheable,
and regression-testable.

## Request surface

`QuizGenerationRequest`: institution, topic, count, difficulty, question types, language, and
optional department / course / subject / unit / concept (the retrieval + metadata dimensions).

## Security

Auth is enforced at the API (`CurrentActor`); prompts and internal evidence text are never returned
(only resolved citation metadata); citation enforcement and governance are never bypassed.

## Performance

Stage latencies are measured and emitted. With retrieval and generation as the dominant costs, the
orchestration overhead (validation + registry + evaluation) is small and single-row/indexed; the
end-to-end budget (<3s) is bounded by the reused retrieval (<300ms target) and generation.

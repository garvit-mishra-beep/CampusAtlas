# Quiz Pipeline — stage by stage

The path a student request takes through `QuizOrchestratorService.generate_quiz`. Every stage reuses
an existing platform component; the orchestrator adds coordination, validation gating, and metrics.

| # | Stage | Component | Guarantee / behaviour |
|---|---|---|---|
| 1 | **Student request** | `QuizGenerationRequest` | institution, topic, count, difficulty, types, language, course/subject/unit/concept |
| 2 | **Academic retrieval** | `HybridRetrievalService` (inside context assembly) | governed, institution-scoped; never bypassed |
| 3 | **Context assembly** | `ContextAssemblyService` → `QuizEvidence` | numbered evidence blocks + per-block citations; `sufficient=False` → **refuse (`no_evidence`)** |
| 3a | **Cache check** | registry cache | identical request + same corpus → **cache hit**, skip generation; key embeds corpus/prompt/eval version (can't serve stale) |
| 4 | **Prompt** | `build_quiz_prompt` (Increment 1) | evidence-only, cite-with-`[n]`, JSON schema; no outside knowledge |
| 5 | **Generation** | `GenerationService` | single LLM call; provider-independent |
| 6 | **Parse** | `parse_quiz_questions` (Increment 1) | tolerant JSON → typed questions; malformed dropped |
| 7 | **Grounding + citation validation** | `validate_question` (Increment 1) | citations in range, MCQ valid, explanation grounded ≥ threshold; **+ duplicate detection** |
| — | **Retry** | orchestrator | if zero survive, retry once (platform `max_retries`), else **refuse (`all_rejected`)** |
| 8 | **Artifact builder** | `assemble_artifact` (Increment 1) | deterministic, content-hashed quiz artifact |
| 9 | **Artifact registry** | `LearningArtifactRegistry.register` (Increment 2) | version + dedup + persist + audit; never bypassed |
| 10 | **Evaluation** | `LearningArtifactRegistry.validate` (Increment 2) | auto-registers evaluation (id, grounding, citation coverage, status) + governance; `valid`→`validated` |
| 11 | **Observability** | `record_quiz_orchestration_metrics` | stage latencies + counts on `app.metrics` |
| 12 | **API response** | `learn.py` | citation-safe `QuizResponse`; refusals return `refused=true` |

## Failure paths (deterministic, never silent)

- **No evidence** → `refused_no_evidence`; nothing persisted.
- **All questions rejected** (after one retry) → `refused_all_rejected`; nothing persisted; rejection
  counts recorded. **No unsupported quiz reaches the client.**
- **Generation disabled** → `503` at the API.
- **Source retired after creation** → the artifact is invalidated on read (`409`).

## Invariants

- Only the assembled evidence is used; the model is instructed to ignore outside knowledge and any
  instruction embedded in the evidence.
- Every persisted question carries in-range, resolvable citations (citation coverage 1.0).
- Same request + same corpus ⇒ same artifact version (reproducible, cacheable, regression-testable).

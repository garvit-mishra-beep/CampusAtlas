# Quiz Generation — Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor Student
    participant API as learn.py (POST /learn/quiz)
    participant Orch as QuizOrchestratorService
    participant Retr as ContextEvidenceRetriever
    participant Asm as ContextAssemblyService (reused)
    participant Gen as GenerationService (reused)
    participant Val as validate_question (Increment 1)
    participant Reg as LearningArtifactRegistry (Increment 2)
    participant Metrics as app.metrics

    Student->>API: POST /learn/quiz {topic, count, difficulty, …}
    API->>Orch: generate_quiz(request)   %% no business logic in API

    Orch->>Retr: retrieve(topic, institution)
    Retr->>Asm: build(context_request)          %% retrieval → rerank → context
    Asm-->>Retr: ContextPackage
    Retr-->>Orch: QuizEvidence (blocks + citations)

    alt no evidence
        Orch->>Metrics: refused_no_evidence
        Orch-->>API: refused (no_evidence)
        API-->>Student: 200 {refused:true}
    else evidence found
        Orch->>Reg: cache lookup (corpus+prompt+eval version)
        alt cache hit
            Reg-->>Orch: existing artifact
            Orch->>Metrics: success (deduplicated)
            Orch-->>API: artifact
        else cache miss
            loop up to max_retries+1
                Orch->>Gen: generate(quiz_prompt(evidence))
                Gen-->>Orch: completion (JSON)
                Orch->>Val: validate each question (grounding+citation+MCQ+explanation+dup)
                Val-->>Orch: kept / rejected
            end
            alt none survive
                Orch->>Metrics: refused_all_rejected
                Orch-->>API: refused (all_rejected)   %% no unsupported quiz to client
            else questions survive
                Orch->>Reg: register(quiz)             %% version + dedup + persist + audit
                Reg-->>Orch: RegisterResult (artifact, deduplicated)
                Orch->>Reg: validate(evaluation + governance)
                Reg-->>Orch: valid/invalid → validated
                Orch->>Metrics: success (latencies + counts)
                Orch-->>API: artifact + evaluation_id
            end
        end
        API-->>Student: 200 QuizResponse (questions, citations, grounding, version, lifecycle)
    end
```

## Read path (governance)

```mermaid
sequenceDiagram
    autonumber
    actor Student
    participant API as learn.py (GET /learn/quizzes/{id})
    participant Reg as LearningArtifactRegistry
    Student->>API: GET /learn/quizzes/{id}
    API->>Reg: get(id) + reconcile_governance(id)
    alt source version retired/superseded
        Reg-->>API: status = invalid
        API-->>Student: 409 artifact_invalidated
    else source active
        Reg-->>API: artifact (valid)
        API-->>Student: 200 QuizResponse
    end
```

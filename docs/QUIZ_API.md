# Quiz API — `/api/v1/learn`

**Module:** `backend/app/api/v1/learn.py`. Thin handlers over `QuizOrchestratorService`; no business
logic. Only these two endpoints are exposed — the registry's own APIs are **not** (a later increment).
All endpoints require authentication (`X-Actor-Id` today; real auth later — unchanged for callers).

## `POST /api/v1/learn/quiz`

Generate a grounded quiz end-to-end (retrieval → generation → validation → registry → evaluation →
observability).

**Request**
```jsonc
{
  "institution_id": "uuid",           // required
  "topic": "academic probation",      // required
  "count": 5,                         // 1–20 (default 5)
  "difficulty": "medium",             // easy|medium|hard|challenge|exam
  "question_types": ["multiple_choice"],  // subset of the 7 types
  "language": "en",                   // en|hi|hinglish
  "department": null, "course": null, "subject": null, "unit": null, "concept": null
}
```

**Response** (`200`)
```jsonc
{
  "refused": false,
  "artifact_id": "uuid",
  "version": "…",                     // deterministic content-hash version
  "questions": [ { "id","type","prompt","correct_answer","explanation","options?","citations","metadata" } ],
  "metadata": { "topic","difficulty","language" },
  "grounding_score": 1.0,
  "citation_coverage": 1.0,
  "evaluation_id": "quiz-eval-…",
  "lifecycle_status": "validated",
  "status": "valid",
  "created_at": "ISO-8601"
}
```

**Refusal** (still `200`, so no unsupported quiz reaches the client): `{ "refused": true, "reason":
"no_evidence" | "all_rejected", "questions": [] }`. `no_evidence` = retrieval found nothing;
`all_rejected` = generated questions all failed grounding/citation/MCQ/duplicate validation (after one
retry).

**Errors:** `401` unauthenticated; `503` generation disabled/unconfigured.

## `GET /api/v1/learn/quizzes/{artifact_id}`

Fetch a persisted quiz artifact.

- `200` — the same `QuizResponse` shape as above (from the stored artifact).
- `404` — not found, or the id is not a quiz artifact.
- `409` — **governance**: the quiz's source document version has been superseded/retired, so it is
  invalidated and not served (`code: artifact_invalidated`). This is checked (reconciled) on every read.

## What is never exposed

The generation prompt, the raw retrieved evidence text, and the registry's internal management APIs.
Only resolved citation *metadata* (document title, section, pages, version) travels to the client.

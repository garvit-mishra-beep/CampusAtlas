# Learning Artifact Registry — HTTP API Specification

**Status:** Specified. The service layer is implemented and tested; these thin HTTP wrappers are the
next sub-increment (2b). All endpoints are admin/authorized and reuse the existing dependency +
error-envelope conventions (as in `app/api/v1/admin.py`).

## Endpoints

### `POST /api/v1/learn/artifacts`
Register an artifact (engines normally call the service directly; this is for tooling/import).
Body = `RegisterInput` (artifact_type, logical_key, institution_id, corpus/prompt/generator versions,
payload, metadata, source refs). Returns the artifact + `deduplicated` flag + `version`. Idempotent:
identical inputs return the existing artifact.

### `GET /api/v1/learn/artifacts/{id}`
Fetch one artifact by id. `404` if absent.

### `GET /api/v1/learn/artifacts`
List with **filtering** (`artifact_type`, `institution_id`, `lifecycle_state`, `status`, `difficulty`,
`bloom`, `course`, `topic`), **pagination** (`limit`, `offset`), and **sorting** (`sort_by` ∈
{created_at, updated_at, grounding_score}, `descending`). Returns `{ items, total, limit, offset }`.

### `GET /api/v1/learn/artifacts/{id}/versions`
Version history for the artifact's `logical_key`, most-recent first.

### `POST /api/v1/learn/artifacts/{id}/validate`
Attach an evaluation result and derive validity (evaluation + governance). Body: `evaluation_id`,
`evaluation_result`, `quality_passed`, `evaluation_version?`. Returns the updated artifact
(status + lifecycle). Promotes Draft→Validated when valid.

### `POST /api/v1/learn/artifacts/{id}/publish`
Lifecycle transition to `published` (legal only; audited). `409` on illegal transition.

### `POST /api/v1/learn/artifacts/{id}/archive`
Lifecycle transition to `archived` (legal only; audited).

## Cross-cutting

- **Authorization:** admin-scoped; institution filtering applied server-side.
- **Errors:** `404` not found; `409` illegal lifecycle transition; `422` bad body; consistent error
  envelope.
- **Performance budgets** (targets): artifact lookup < 50ms, cache lookup < 10ms, version lookup <
  100ms, validation < 500ms — the indexed single-row / logical-key queries and the in-memory cache are
  designed to meet these; a load test is part of 2b.
- **Governance:** a `GET`/validate never returns an artifact as usable if its source versions are no
  longer active — reconciliation runs on validate and can be scheduled (via the existing jobs surface)
  to sweep on corpus changes.

## Schemas

Request/response schemas mirror `RegisterInput` / `LearningArtifact` / `LearningArtifactEvent` and
reuse the platform's citation/metadata shapes so the frontend trust furniture works unchanged.

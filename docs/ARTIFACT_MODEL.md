# Learning Artifact — Data Model

**Tables:** `learning_artifacts`, `learning_artifact_events` (migration `0010_learning_artifacts`).
**Model:** `backend/app/models/learning.py`.

Every learning artifact is one row in `learning_artifacts`. Identity is immutable (the `version` is a
content hash); only lifecycle/status/evaluation fields mutate, and every lifecycle move is recorded
append-only in `learning_artifact_events`. Nothing already stored elsewhere is duplicated — source
evidence is *referenced* (chunk / document-version ids), not copied.

## `learning_artifacts`

| Column | Type | Purpose |
|---|---|---|
| `id` | UUID PK | surrogate key |
| `logical_key` | str (idx) | identifies the "same" artifact across versions (e.g. `quiz:inst:topic:difficulty`) |
| `artifact_type` | str (idx) | quiz / flashcard / practice / assessment / revision / study_plan |
| `version` | str (idx) | **deterministic** content-hash version (unique per `logical_key`) |
| `content_hash` | str (idx) | hash of the artifact payload |
| `corpus_version` | str | corpus snapshot the evidence came from |
| `prompt_version` | str | generator prompt version |
| `generator_version` | str | engine version |
| `evaluation_version` | str | evaluation ruleset version |
| `institution_id` | UUID (idx) | tenant scope |
| `grounding_score` | float | mean grounding of the artifact |
| `citation_coverage` | float | fraction of items fully cited |
| `difficulty`,`bloom`,`course`,`subject`,`unit`,`topic`,`concept` | str? (some idx) | learning metadata (denormalised for filtering; full copy in `learning_metadata`) |
| `source_chunk_ids` | JSON | evidence chunks (reference) |
| `source_document_version_ids` | JSON | **governance inheritance** anchor (reference) |
| `citation_ids` | JSON | resolved citation ids |
| `payload` | JSON | the artifact content (e.g. questions/cards) |
| `generation_metadata` | JSON? | provider/model/tokens/latency |
| `learning_metadata` | JSON? | full learning metadata (objective, prerequisites, related concepts…) |
| `observability_metadata` | JSON? | per-artifact metrics snapshot |
| `status` | str (idx) | health: `pending` / `valid` / `invalid` (governance + evaluation) |
| `lifecycle_state` | str (idx) | `draft`…`deleted` (see ARTIFACT_LIFECYCLE.md) |
| `evaluation_id`,`evaluation_result` | str?/JSON? | evaluation linkage |
| `created_at`,`updated_at` | ts | timestamps |

**Constraint:** `UNIQUE(logical_key, version)` — the deduplication guarantee at the schema level.
**Indexes:** on every filter/lookup column (logical_key, type, version, content_hash, institution_id,
difficulty, bloom, course, topic, status, lifecycle_state).

## `learning_artifact_events` (append-only)

| Column | Type | Purpose |
|---|---|---|
| `id` | UUID PK | |
| `artifact_id` | UUID FK (idx) | → `learning_artifacts.id` |
| `from_state` | str? | prior lifecycle state (null on create) |
| `to_state` | str | new lifecycle state |
| `action` | str | create / transition / validate / governance_invalidate |
| `actor_id` | UUID? | who acted |
| `reason` | text? | why |
| `created_at` | ts | when |

Immutable: rows are only ever inserted. This is the artifact's auditable history.

## Status vs. lifecycle

`status` (health/validity) and `lifecycle_state` are **separate axes**. An artifact can be
`published` (lifecycle) yet become `invalid` (status) when a source version is retired — at which
point governance reconciliation flags it so it is never served, without rewriting its lifecycle.

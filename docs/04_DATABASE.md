# CampusAtlas — 04. Database & Governance Model

**Companion docs:** `02_TRD.md` (requirements), `03_ARCHITECTURE.md` (system structure), `05_RAG_PIPELINE.md` (how this schema is queried during retrieval), `adr/ADR-001-Postgres.md` (why this database)

---

# 1. Data Model

## 1.1 `documents`

| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | Unique document identity |
| `title` | text | |
| `source_type` | enum | `regulation`, `policy`, `circular`, `notice`, `fee_schedule`, `dept_admin_notice` — maps to PRD §7 Knowledge Model |
| `priority_tier` | int | 1–5, maps to PRD §8 Knowledge Source Hierarchy |
| `institution_id` | UUID FK | Reserved from day one for multi-university scalability (PRD §12), even though V1 deploys to one institution |
| `department` | text, nullable | For departmental administrative notices |
| `language` | text | ISO 639-1 code; BGE-M3 is multilingual, so this is stored rather than assumed |
| `created_by` | UUID FK → `users` | |
| `created_at` | timestamptz | |
| `updated_at` | timestamptz | |

## 1.2 `document_versions`

Versioning is its own table, not a column on `documents`, so the audit trail is a natural query rather than a bolt-on log.

| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `document_id` | UUID FK → `documents` | |
| `version_number` | int | Monotonically increasing per document |
| `lifecycle_status` | enum | `draft`, `active`, `superseded`, `retired` |
| `effective_date` | timestamptz | |
| `publication_date` | timestamptz, nullable | |
| `file_path` | text | Original file in object storage |
| `checksum` | text | SHA-256 of the uploaded file — detects tampering between upload and processing, and gives an audit anchor if authenticity is later questioned |
| `raw_text` | text | Docling-extracted text, pre-chunking |
| `superseded_by` | UUID FK → `document_versions`, nullable | Set when a newer version becomes active |
| `uploaded_by` | UUID FK → `users` | |
| `created_at` | timestamptz | |
| `updated_at` | timestamptz | |

**Constraint:** at most one `document_versions` row per `document_id` may have `lifecycle_status = 'active'` at any time — enforced via a partial unique index, not application logic alone.

```sql
CREATE UNIQUE INDEX one_active_version_per_document
ON document_versions (document_id)
WHERE lifecycle_status = 'active';
```

## 1.3 `chunks`

| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `document_version_id` | UUID FK → `document_versions` | |
| `section_path` | text | e.g. `"4.2.1"` — structural position, used for context retention |
| `section_heading` | text | Carried into the chunk so it's self-contained if quoted alone |
| `content` | text | |
| `page_number` | int, nullable | For citation page references |
| `dense_embedding` | `vector(1024)` | BGE-M3 dense output |
| `sparse_embedding` | `sparsevec` | BGE-M3 sparse output, native pgvector ≥0.7.0 type — see ADR-001/ADR-003 |
| `references_section` | text[], nullable | Section paths this chunk explicitly references (e.g. "as defined in Section 4.1") |
| `created_at` | timestamptz | |

## 1.4 `audit_log`

| Column | Type | Notes |
|---|---|---|
| `id` | UUID PK | |
| `actor_id` | UUID FK → `users` | |
| `action` | enum | `upload`, `replace`, `retire`, `delete`, `query` |
| `target_id` | UUID | `document_id` or `document_version_id` |
| `metadata` | jsonb | |
| `created_at` | timestamptz | |

Every administrative action is logged here (PRD §12, Auditability).

---

# 2. Metadata Schema — Full Field Reference

Consolidating the fields above into one reference, since metadata quality directly determines retrieval and governance correctness — this is not incidental data:

| Field | Lives On | Purpose |
|---|---|---|
| Document UUID | `documents.id` | Identity |
| Institution | `documents.institution_id` | Multi-tenancy boundary |
| Department | `documents.department` | Departmental scoping |
| Source type | `documents.source_type` | Knowledge Model category (PRD §7) |
| Priority | `documents.priority_tier` | Knowledge Source Hierarchy (PRD §8) |
| Language | `documents.language` | Multilingual retrieval correctness |
| Version | `document_versions.version_number` | Audit trail ordering |
| Lifecycle | `document_versions.lifecycle_status` | Governance enforcement |
| Effective date | `document_versions.effective_date` | When a version takes institutional effect |
| Uploaded by | `document_versions.uploaded_by` | Accountability |
| Checksum | `document_versions.checksum` | Tamper detection, authenticity audit |
| Created at / Updated at | on every table | Standard auditability |

---

# 3. Document Governance Implementation

Governance is enforced at the schema and query level, not application-layer convention — so it can't be bypassed by a code path that forgets to check.

## 3.1 Lifecycle Transitions

```
draft ──(publish)──▶ active ──(replace)──▶ superseded
                        │
                        └──(retire)──▶ retired
```

* **Publish** (`draft → active`): only allowed if no other version of the same document is currently `active` (enforced by the unique index in §1.2). This is also the system's primary security boundary against document poisoning — see `02_TRD.md` §7.2.
* **Replace**: uploading a new version of an existing document is a single transaction — the old version's `lifecycle_status` flips to `superseded` and `superseded_by` is set, *and* the new version's status flips to `active`, atomically. There is no intermediate state where both are active.
* **Retire**: an administrator can retire an `active` document without replacement (e.g. an expired circular), moving it directly to `retired`.

## 3.2 Retrieval-Time Enforcement

Governance filtering happens as a `WHERE` clause on the vector query itself, not as a post-filter on results:

```sql
SELECT c.*, dv.lifecycle_status
FROM chunks c
JOIN document_versions dv ON c.document_version_id = dv.id
WHERE dv.lifecycle_status = 'active'
ORDER BY c.dense_embedding <=> :query_embedding
LIMIT :top_k;
```

The `lifecycle_status = 'active'` predicate is evaluated as part of the same index scan as the similarity search — a `superseded` or `draft` chunk is never in the candidate set, not filtered out afterward. This is the schema-level implementation of the governance filter step shown in `03_ARCHITECTURE.md`'s query sequence diagram.

**Required test case:** retire a document mid-test-run and assert its chunks never appear in top-K results, not just that they're absent from the final answer.

---

# Changelog

**v1.0** — Split out of the monolithic TRD. Expanded metadata schema with `department`, `language`, `checksum`, `uploaded_by`, `updated_at` (only partially present before this split) and added §2, a consolidated metadata field reference, since metadata completeness was flagged as directly impacting retrieval quality.

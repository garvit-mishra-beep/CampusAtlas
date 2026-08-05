# ADR-006: BGE-M3 Operational Contract — Dimensions, Licensing, Upgrade & Rollback

**Status:** Accepted — *extends* ADR-003, does not supersede it
**Related:** `ADR-003-BGE-M3.md` (the decision of record), `ADR-004-Hybrid-Retrieval.md`, `05_RAG_PIPELINE.md`, `04_DATABASE.md`

## Context

ADR-003 already decided **that** CampusAtlas uses BGE-M3, and why, versus hosted
dense-only APIs and versus a split dense+BM25 pipeline. It is Accepted and this
ADR does not re-open it.

What ADR-003 does **not** record is everything Phase 4 (Semantic Indexing) needs
in order to build the index deliberately rather than incidentally: the specific
open-weight alternatives that were reconsidered, the licence the corpus is now
bound to, the exact dimensions the schema commits to, and — most importantly —
how the model is ever *changed* once a corpus of embeddings exists. A model swap
after indexing is not a code change; it is a corpus migration.

## Decision

Retain BGE-M3 (ADR-003). Record here the operational contract that binds it.

### Alternatives reconsidered (open-weight, self-hostable)

**e5-large / multilingual-e5-large.** Strong multilingual dense retrieval, well-benchmarked.
**Rejected because:** dense-only. Satisfying PRD §10.2's hybrid requirement would
mean bolting on a second, independently-tuned sparse pipeline — the exact
coupling ADR-003 rejected.

**GTE (gte-large / gte-multilingual).** Competitive dense quality, permissive licence.
**Rejected because:** dense-only, same objection as e5. `gte-multilingual-base`
does expose a sparse head, but its sparse output is not as widely validated for
exact-term matching (section numbers, "75%") as BGE-M3's, which is the specific
weakness hybrid retrieval exists to cover here.

**Nomic Embed (nomic-embed-text-v1.5).** Long context (8192), Matryoshka dims.
**Rejected because:** dense-only, and English-centric. PRD's multilingual scope
(institutional documents may be non-Latin script) is a first-class requirement,
not a future nicety.

**OpenAI `text-embedding-3`.** Already rejected in ADR-003 (proprietary,
dense-only, institutional content leaves self-hosted infrastructure). Unchanged.

BGE-M3 remains the only candidate that produces **dense and sparse from a single
multilingual pass**, which is what keeps the two RRF legs (ADR-004) consistent
by construction rather than by tuning.

### Licensing

BGE-M3 (`BAAI/bge-m3`) is released under **MIT**. Model weights and inference are
self-hosted; no institutional document text leaves the deployment boundary
(`02_TRD.md` §7.1, Secrets/Encryption). There is no per-call cost and no
data-residency exposure — the two objections that disqualified hosted APIs.

### Dimensions (what the schema commits to)

| Representation | Type | Dimension | Operator (Phase 5) |
|---|---|---|---|
| Dense | `vector` | **1024** | cosine (`<=>`), per `05_RAG_PIPELINE.md` §3.1 |
| Sparse | `sparsevec` | **250002** (XLM-RoBERTa vocabulary) | inner product, per §3.1 |

Sparse vectors are **pruned to the top-N terms by weight** (`EMBEDDING_MAX_SPARSE_TERMS`,
default 1000). This is not a quality choice, it is a hard constraint: pgvector's
HNSW index rejects `sparsevec` values with more than 1000 non-zero elements.
Pruning by weight discards only the lowest-signal tokens.

### Auxiliary full-text index (a boundary, not a leg)

Phase 4 also builds a PostgreSQL `tsvector` (`chunks.search_vector`, GIN-indexed,
weighted: heading `A`, section path `B`, content `C`, department `D`), generated
by the database from the row so it can never drift from `content`.

**This is an auxiliary index with no retrieval role.** ADR-004 states RRF fusion
assumes *two* independently meaningful ranked lists, and ADR-003 explicitly
stores sparse as `sparsevec`, "not `tsvector`". Adding FTS as a third RRF leg
would invalidate ADR-004's stated assumption and re-introduce the split pipeline
ADR-003 rejected.

> **Phase 5 must not add `search_vector` as a third fusion leg without a new ADR.**
> It exists for operational lookup (debugging, admin search over the corpus,
> exact-phrase spot checks), not for the answer path.

### Upgrade strategy

The embedding model is an implementation detail; the **index is the product**.
Every chunk therefore records `embedding_model`, `embedding_version`, and
`embedding_checksum` (SHA-256 of the exact text embedded).

A model or version change is a corpus migration, executed as:

1. Change `EMBEDDING_MODEL` / `EMBEDDING_VERSION` in the environment.
2. Every chunk's `(embedding_model, embedding_version)` no longer matches the
   configured pair, so `IncrementalIndexService` marks it stale — no code change,
   no manual backfill script.
3. Re-run indexing. Batches are checkpointed and resumable; unchanged chunks with
   a matching model+version+checksum are skipped, so a re-run after an
   interruption costs only the remainder.
4. If the dense dimension changes, the `vector(N)` column changes with it: that
   is an Alembic migration, and the old vectors are necessarily discarded.

Because `(model, version, checksum)` is stored per row, a corpus can be *partially*
migrated and still be internally consistent — every row states exactly which
model produced it.

### Rollback strategy

Rollback is the upgrade path run backwards, with one guarantee that makes it safe:
a chunk is never left half-indexed. Dense, sparse, and FTS for a given chunk are
written in one transaction (`05_RAG_PIPELINE.md` consistency requirement), and
`search_vector` is database-generated, so it cannot disagree with `content`.

* **Same dimension** (e.g. a BGE-M3 point release): revert the env vars and
  re-run indexing. Stale rows are re-embedded; nothing is dropped.
* **Different dimension** (a different model family): roll the Alembic migration
  back to the previous `vector(N)`, then re-index. The corpus is rebuilt, not
  patched — mixing dimensions in one column is not representable, and pretending
  otherwise would be the failure mode this ADR exists to prevent.
* **Governance is unaffected either way.** Retrieval filters active documents by
  joining `document_versions` (`04_DATABASE.md` §3.2), never by trusting a value
  denormalized onto the chunk, so a partially re-indexed corpus can never surface
  a superseded document.

## Consequences

* Business logic depends on `EmbeddingProvider`, never on BGE-M3 (see
  `app/embedding/provider.py`); `BGEM3Provider` is the only implementation and is
  loaded lazily, so the API process never imports the ML stack.
* `FlagEmbedding` (and its torch dependency) is an **optional extra** (`[embedding]`),
  installed in the worker image only — mirroring how Docling is handled in Phase 3B.
* The sparse-term cap (1000) is a pgvector index constraint, not a model
  constraint. If pgvector lifts it, `EMBEDDING_MAX_SPARSE_TERMS` is the one knob
  to change.
* Revisit this ADR if BGE-M3 stops being maintained, if a single model begins to
  outperform it on *both* dense and exact-term retrieval for multilingual
  regulatory text, or if pgvector's `sparsevec` support materially changes.

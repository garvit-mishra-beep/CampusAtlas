# ADR-001: PostgreSQL 16 + pgvector as the Primary Data Store

**Status:** Accepted
**Related:** `04_DATABASE.md`, `02_TRD.md` §2 (Design Goals)

## Context

The system needs both relational governance metadata (document lifecycle, versions, audit trail) and vector similarity search (dense + sparse embeddings for retrieval). PRD §10.2 requires governance filtering to happen in the *same query* as similarity search, not as a second round-trip.

## Decision

Use PostgreSQL 16 with the pgvector extension (≥0.7.0, for native `sparsevec` support) as the single data store for both governance metadata and vectors.

## Alternatives Considered

**Dedicated vector database (Qdrant, Weaviate, Milvus).** Faster raw approximate-nearest-neighbor search at large scale, and some (Qdrant) have native hybrid-search support out of the box.

**Rejected because:** a dedicated vector DB splits governance metadata (relational) from vectors across two systems. Enforcing "never retrieve a superseded document" would then require either a second lookup after vector search (exactly the post-hoc-filter pattern the PRD explicitly rejects) or keeping two systems in sync. At V1's expected scale — one institution's worth of regulatory documents — pgvector's HNSW index is fast enough that the raw-speed advantage of a dedicated vector DB doesn't translate into a real V1 benefit.

## Consequences

* Governance filtering is a `WHERE` clause in the same query as the similarity search — see `04_DATABASE.md` §3.2.
* Revisit this decision if multi-university scale (PRD §12) makes single-database vector search a genuine bottleneck — not before, per Design Goal 4 (Simplicity over infrastructure).

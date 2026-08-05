# ADR-003: BGE-M3 as the Embedding Model

**Status:** Accepted
**Related:** `05_RAG_PIPELINE.md`, ADR-004 (Hybrid Retrieval)

## Context

PRD §10.2 requires hybrid retrieval (dense + sparse) for this domain, since exact terms — section numbers, policy names, numeric thresholds like "75% attendance" — matter and pure dense/semantic retrieval tends to blur them.

## Decision

Use BGE-M3, self-hosted, as the embedding model for both dense and sparse chunk representations.

## Alternatives Considered

**OpenAI `text-embedding-3` (or similar hosted embedding APIs).** Strong general-purpose quality, no self-hosting burden.
**Rejected because:** proprietary and dense-only — per-call cost, and institutional document content leaves self-hosted infrastructure on every embedding call. It also doesn't produce a sparse representation, which would require a second embedding model or a separate full-text pipeline to satisfy the hybrid-retrieval requirement.

**A separate dense model + a separate sparse/BM25 pipeline (e.g. a general dense embedder plus Postgres full-text search).** More modular in principle.
**Rejected because:** two independently-tuned representations (different tokenization, different notion of relevance) are harder to keep aligned than one model that produces both from a single pass. BGE-M3 generates dense and sparse representations together, which keeps the two retrieval legs consistent by construction.

## Consequences

* Sparse representations are stored as native pgvector `sparsevec` (≥0.7.0), not `tsvector` — see `04_DATABASE.md` §1.3.
* Self-hosting BGE-M3 means inference infrastructure (GPU or CPU-optimized serving) is the project's responsibility, not a hosted API's — factor this into the deployment topology (`03_ARCHITECTURE.md` §9).

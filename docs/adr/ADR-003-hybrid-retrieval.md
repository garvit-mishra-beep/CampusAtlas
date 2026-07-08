# ADR-003 — Hybrid retrieval (dense + sparse + RRF + cross-encoder rerank)

**Status:** Accepted

## Context

Policy questions mix semantic phrasing ("can I get more time on an assignment?")
with exact terms that must match precisely (course codes, fee names, dates).
Dense (embedding) retrieval captures paraphrase but can miss rare exact tokens;
sparse (BM25) retrieval nails exact terms but misses paraphrase. Neither alone is
sufficient for a trustworthy institutional corpus.

## Decision

Combine both:

1. **Dense** — `BAAI/bge-large-en-v1.5` embeddings in Qdrant (cosine).
2. **Sparse** — BM25 over chunk text stored in the Qdrant payload.
3. **Fusion** — Reciprocal Rank Fusion (RRF, k=60) merges the two rankings.
4. **Rerank** — a cross-encoder (`BAAI/bge-reranker-v2-m3`) reorders the fused
   top-k for precision.

Filtering (tier/department) is applied at retrieval time so access control and
relevance are enforced together.

## Consequences

- Higher recall and precision than either retriever alone, at the cost of more
  moving parts and heavier models (embedder + reranker).
- **Performance debt (P1-1):** the retriever, its models, and the BM25 corpus
  statistics are currently rebuilt per request. This must move to
  process-lifetime singletons before load testing — tracked in
  `../../DEFECT_REGISTER.md`; it does not change the retrieval design itself.
- Filter translation to Qdrant must support range operators for the tier cap
  (the original bug is **P0-2**, fixed on `fix/p0-2-tier-filter`).
- Point-identity and collection naming must stay consistent across
  ingest/retrieve/delete (**P0-1**, **P1-2**).

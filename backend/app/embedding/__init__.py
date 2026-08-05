"""Semantic indexing (Phase 4).

Turns validated chunks into searchable representations:

    Chunk → EmbeddingPlanner → EmbeddingGenerator → IndexBuilder → Persistence
                                                                 → READY_FOR_RETRIEVAL

The embedding model is an implementation detail; the semantic index is the
product. Business logic depends on `EmbeddingProvider`, never on BGE-M3
(ADR-003, ADR-006).

No retrieval, no search, no fusion — this phase only builds the index.
"""

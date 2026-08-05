"""Corpus engineering — structural chunking (Phase 3C).

Turns a `NormalizedDocument` into semantically complete, metadata-rich retrieval
units. Chunking here is knowledge engineering, not text splitting: structure
(sections, clauses, tables, lists) decides the boundaries; token limits are only
a ceiling for the rare oversized unit (docs/05 §2.2).

    NormalizedDocument → ChunkPlanner → StructuralChunker → ChunkValidator → ChunkRepository

No embeddings, no vectors, no retrieval — this phase produces the corpus only.
"""

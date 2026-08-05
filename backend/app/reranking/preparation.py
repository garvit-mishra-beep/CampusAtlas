"""Candidate preparation — what the cross-encoder actually scores (brief §3).

The reranker must judge relevance against *the same evidence the LLM will later
consume* (brief §3). That evidence is the contextualized chunk: its document
title, its heading hierarchy, and its verbatim content — exactly the Phase 3C /
Phase 4 contextualization contract (`app.embedding.inputs.embedding_input`),
extended with the document title so the model can disambiguate two similarly
worded clauses from different policies.

Citation metadata (page references, department, effective date) travels *with*
the candidate for display and validation, but is deliberately not concatenated
into the scoring passage: it is not part of the answer text the LLM grounds on,
and injecting "page 5, dept Registrar" as tokens dilutes the relevance signal
rather than sharpening it. This is a justified deviation from a literal reading
of brief §3 (documented in ADR-008): substance over literal token inclusion.

`build_passage` is pure and deterministic — the same chunk always yields the
same passage, so scores are reproducible (brief: Deterministic Ranking).
"""

from __future__ import annotations

from app.models.chunk import Chunk


def build_passage(chunk: Chunk, *, title: str | None = None) -> str:
    """The passage handed to the cross-encoder: title + heading path + content.

    Mirrors `embedding_input` (heading path + verbatim content) and prepends the
    document title when known. Never mutates the chunk.
    """
    parts: list[str] = []
    if title:
        parts.append(title.strip())
    if chunk.heading_path:
        parts.append(" > ".join(chunk.heading_path))
    parts.append(chunk.content)
    return "\n".join(p for p in parts if p)

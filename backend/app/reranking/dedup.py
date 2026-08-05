"""Duplicate suppression — collapse redundant evidence (brief §6).

The candidate set can contain the *same* regulation more than once: an identical
chunk re-embedded under a different id, or two overlapping chunks from the same
document version that quote the same clause. Returning all of them wastes the
top-K budget on redundancy the LLM would only have to de-duplicate itself.

Two chunks are duplicates iff they are:

* **Identical** — same `content_hash`; or
* **Overlapping** — same `document_version_id` AND overlapping element spans.

Both keys are *within a single document version*, so this can never collapse two
different documents at the same `priority_tier` — same-priority alternatives are
preserved for conflict surfacing (docs/05 §3.6, ADR-008). The input is assumed
sorted best-first, so the first occurrence is always the highest-scored
representative; later duplicates are absorbed into it (their ids recorded for the
audit trail) rather than silently dropped.

Pure and order-preserving among the kept candidates.
"""

from __future__ import annotations

from app.reranking.types import RerankCandidate


def _overlaps(a: RerankCandidate, b: RerankCandidate) -> bool:
    """True iff a and b are overlapping chunks of the same document version."""
    ca, cb = a.chunk, b.chunk
    if ca.document_version_id != cb.document_version_id:
        return False
    return ca.start_element <= cb.end_element and cb.start_element <= ca.end_element


def suppress_duplicates(
    ranked: list[RerankCandidate],
) -> tuple[list[RerankCandidate], list[str]]:
    """Return (deduplicated candidates, ids of suppressed duplicates).

    `ranked` must be sorted best-first. The kept representative of each duplicate
    group records the absorbed ids on `suppressed_duplicates`.
    """
    kept: list[RerankCandidate] = []
    removed: list[str] = []
    seen_hashes: dict[str, RerankCandidate] = {}

    for candidate in ranked:
        chunk = candidate.chunk
        representative: RerankCandidate | None = seen_hashes.get(chunk.content_hash)
        if representative is None:
            representative = next((k for k in kept if _overlaps(k, candidate)), None)

        if representative is not None:
            chunk_id = str(chunk.id)
            representative.suppressed_duplicates.append(chunk_id)
            removed.append(chunk_id)
            continue

        kept.append(candidate)
        seen_hashes[chunk.content_hash] = candidate

    return kept, removed

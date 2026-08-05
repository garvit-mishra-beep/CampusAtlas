"""What actually gets embedded, and how staleness is decided.

Two small functions, but they carry the whole reproducibility contract:

* `embedding_input` — the exact text handed to the provider. It is Phase 3C's
  documented contract (`PlannedChunk.contextualized_text()`): the heading path
  plus the verbatim chunk body, so a chunk is independently meaningful when
  retrieved alone (docs/05 §2.2) while `content` stays verbatim (PRD §4.2).

* `embedding_checksum` — SHA-256 of that exact text. NOT of the vector: a
  checksum of the output cannot tell you whether the input changed, and telling
  that is the entire point (brief §8, ADR-006).
"""

from __future__ import annotations

import hashlib

from app.models.chunk import Chunk


def embedding_input(chunk: Chunk) -> str:
    """The text to embed: heading path + verbatim content."""
    if not chunk.heading_path:
        return chunk.content
    header = " > ".join(chunk.heading_path)
    return f"{header}\n\n{chunk.content}"


def embedding_checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def is_stale(chunk: Chunk, *, model: str, version: str) -> bool:
    """Whether a chunk needs (re-)embedding (brief §8).

    Stale when it has never been embedded, when the configured model/version no
    longer matches what produced it (ADR-006's upgrade path), or when its
    embedded text no longer hashes to the stored checksum (content changed).
    """
    if not chunk.is_embedded or chunk.embedding_checksum is None:
        return True
    if chunk.embedding_model != model or chunk.embedding_version != version:
        return True
    return chunk.embedding_checksum != embedding_checksum(embedding_input(chunk))

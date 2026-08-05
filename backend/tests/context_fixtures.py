"""Builders for Phase 7 context-assembly tests.

`make_block` builds a lightweight `EvidenceBlock` over a `SimpleNamespace` chunk:
the pure assembly functions read only plain attributes, so a full ORM `Chunk` is
unnecessary for unit tests (integration tests exercise real chunks end-to-end).
"""

from __future__ import annotations

import hashlib
import uuid
from types import SimpleNamespace
from typing import Any

from app.context.tokens import count_tokens
from app.context.types import (
    AssemblyTimings,
    BlockOrigin,
    Citation,
    ContextPackage,
    EvidenceBlock,
)
from app.models.enums import ChunkType


def make_block(
    *,
    content: str = "text",
    role: ChunkType = ChunkType.PARAGRAPH,
    version_id: uuid.UUID | None = None,
    document_id: uuid.UUID | None = None,
    section_path: str = "1",
    chunk_index: int = 0,
    rerank_rank: int = 1,
    score: float = 0.5,
    token_count: int | None = None,
    origin: BlockOrigin = BlockOrigin.RETRIEVED,
    group_id: int | None = None,
    structured: dict[str, Any] | None = None,
    chunk_id: uuid.UUID | None = None,
    content_hash: str | None = None,
    page_start: int | None = None,
    page_end: int | None = None,
    heading_path: list[str] | None = None,
    section_heading: str | None = None,
    rendered_text: str | None = None,
    complete_citation: bool = True,
) -> EvidenceBlock:
    cid = chunk_id or uuid.uuid4()
    did = document_id or uuid.uuid4()
    vid = version_id or uuid.uuid4()
    chunk = SimpleNamespace(
        id=cid,
        content=content,
        content_hash=content_hash or hashlib.sha256(content.encode()).hexdigest(),
        document_id=did,
        document_version_id=vid,
        section_path=section_path,
        section_heading=section_heading,
        heading_path=heading_path or [],
        chunk_index=chunk_index,
        page_start=page_start,
        page_end=page_end,
        structured_content=structured,
        chunk_type=role,
    )
    citation = Citation(
        chunk_id=str(cid),
        document_id=str(did),
        document_version_id=str(vid) if complete_citation else "",
        section_path=section_path,
        section_heading=section_heading,
        heading_path=list(chunk.heading_path),
        page_start=page_start,
        page_end=page_end,
    )
    return EvidenceBlock(
        chunk=chunk,  # type: ignore[arg-type]
        citations=[citation],
        role=role,
        rerank_rank=rerank_rank,
        cross_encoder_score=score,
        token_count=token_count if token_count is not None else count_tokens(content),
        origin=origin,
        group_id=group_id,
        rendered_text=rendered_text,
    )


def make_package(
    blocks: list[EvidenceBlock],
    *,
    query: str = "What is the attendance rule?",
    sufficient: bool = True,
    confidence: float = 0.9,
) -> ContextPackage:
    """A minimal ContextPackage for generation tests. `rerank` is a stub since
    generation reads only the query, blocks, and sufficiency flags."""
    from types import SimpleNamespace

    return ContextPackage(
        query=query,
        blocks=blocks,
        token_count=sum(b.token_count for b in blocks),
        token_budget=8000,
        confidence=confidence,
        sufficient=sufficient and bool(blocks),
        trace=[],
        timings=AssemblyTimings(),
        rerank=SimpleNamespace(candidates=[]),  # type: ignore[arg-type]
        retrieved_count=len(blocks),
    )

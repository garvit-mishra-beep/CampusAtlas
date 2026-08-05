"""Context compression — lossless only (brief §8).

The only compression permitted is **merging adjacent chunks**: two consecutive
chunks of the same document version are combined into one block whose text is the
**verbatim** concatenation of both, with their citations unioned. Nothing is
summarized, paraphrased, rewritten, or inferred (rules #2, #3) — the bytes are
identical, only the block boundary moves.

Opt-in (`merge_adjacent`), off by default. Reconstructed tables/lists and grouped
rule/exception blocks are never merged (their boundaries are meaningful). Pure.
"""

from __future__ import annotations

from app.context.tokens import count_tokens
from app.context.types import AssemblyDecision, EvidenceBlock
from app.models.enums import ChunkType

_UNMERGEABLE = {ChunkType.TABLE, ChunkType.LIST}


def compress(
    blocks: list[EvidenceBlock], *, merge_adjacent: bool
) -> tuple[list[EvidenceBlock], int, list[AssemblyDecision]]:
    if not merge_adjacent:
        return blocks, 0, []

    result: list[EvidenceBlock] = []
    decisions: list[AssemblyDecision] = []
    merged_away = 0
    i = 0
    while i < len(blocks):
        run = [blocks[i]]
        j = i + 1
        while j < len(blocks) and _can_merge(run[-1], blocks[j]):
            run.append(blocks[j])
            j += 1
        if len(run) > 1:
            result.append(_merge_run(run))
            merged_away += len(run) - 1
            decisions.append(
                AssemblyDecision(
                    stage="compression",
                    action="merged_adjacent",
                    detail=f"verbatim-joined {len(run)} consecutive chunks",
                    chunk_id=str(run[0].chunk.id),
                )
            )
        else:
            result.append(run[0])
        i = j
    return result, merged_away, decisions


def _can_merge(a: EvidenceBlock, b: EvidenceBlock) -> bool:
    return (
        a.chunk.document_version_id == b.chunk.document_version_id
        and b.chunk.chunk_index == a.chunk.chunk_index + 1
        and a.role not in _UNMERGEABLE
        and b.role not in _UNMERGEABLE
        and a.group_id == b.group_id
        and a.rendered_text is None
        and b.rendered_text is None
    )


def _merge_run(run: list[EvidenceBlock]) -> EvidenceBlock:
    primary = run[0]
    text = "\n\n".join(b.text for b in run)
    citations = [c for b in run for c in b.citations]
    return EvidenceBlock(
        chunk=primary.chunk,
        citations=citations,
        role=primary.role,
        rerank_rank=min(b.rerank_rank for b in run),
        cross_encoder_score=max(b.cross_encoder_score for b in run),
        token_count=count_tokens(text),
        origin=primary.origin,
        group_id=primary.group_id,
        merged_chunk_ids=[str(b.chunk.id) for b in run[1:]],
        rendered_text=text,
    )

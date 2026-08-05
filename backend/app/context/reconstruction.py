"""Table & list reconstruction (brief §5, §6).

An oversized table or list is split across chunks at ingest (rows split with the
header repeated; lists split between top-level items — see `StructuralChunker`).
Reconstruction merges those split pieces back into one logical block by
concatenating their **verbatim** `structured_content` — no cell, row, or item is
altered, so it is lossless (rules #1–#3). A whole (unsplit) table/list is a single
block and is left untouched.

Grouping key is `(document_version_id, section_path)` + type, so pieces of one
table can never merge with a different table or document.
"""

from __future__ import annotations

from typing import Any

from app.context.tokens import count_tokens
from app.context.types import AssemblyDecision, EvidenceBlock
from app.models.enums import ChunkType


def render_table(struct: dict[str, Any]) -> str:
    lines: list[str] = []
    if struct.get("caption"):
        lines.append(str(struct["caption"]))
    headers = struct.get("headers") or []
    if headers:
        lines.append(" | ".join(str(h) for h in headers))
    for row in struct.get("rows") or []:
        lines.append(" | ".join(str(c) for c in row))
    return "\n".join(lines)


def render_list(struct: dict[str, Any]) -> str:
    ordered = bool(struct.get("ordered"))
    lines: list[str] = []

    def walk(items: list[dict[str, Any]], depth: int) -> None:
        for index, item in enumerate(items, start=1):
            marker = f"{index}." if ordered else "-"
            lines.append(f"{'  ' * depth}{marker} {item.get('text', '')}")
            walk(item.get("children") or [], depth + 1)

    walk(struct.get("items") or [], 0)
    return "\n".join(lines)


def _key(block: EvidenceBlock) -> tuple[str, str]:
    return (str(block.chunk.document_version_id), block.chunk.section_path)


def _merge(members: list[EvidenceBlock], *, is_table: bool) -> EvidenceBlock:
    ordered = sorted(members, key=lambda b: b.chunk.chunk_index)
    primary = ordered[0]
    base = dict(primary.chunk.structured_content or {})
    if is_table:
        rows: list[Any] = []
        for m in ordered:
            rows.extend((m.chunk.structured_content or {}).get("rows") or [])
        base["rows"] = rows
        base["num_rows"] = len(rows) + (1 if base.get("headers") else 0)
        rendered = render_table(base)
    else:
        items: list[Any] = []
        for m in ordered:
            items.extend((m.chunk.structured_content or {}).get("items") or [])
        base["items"] = items
        rendered = render_list(base)

    citations = [c for m in ordered for c in m.citations]
    return EvidenceBlock(
        chunk=primary.chunk,
        citations=citations,
        role=primary.role,
        rerank_rank=min(m.rerank_rank for m in ordered),
        cross_encoder_score=max(m.cross_encoder_score for m in ordered),
        token_count=count_tokens(rendered),
        origin=primary.origin,
        group_id=primary.group_id,
        merged_chunk_ids=[str(m.chunk.id) for m in ordered[1:]],
        rendered_text=rendered,
    )


def _reconstruct(
    blocks: list[EvidenceBlock], *, role: ChunkType, cap: int
) -> tuple[list[EvidenceBlock], int, list[AssemblyDecision]]:
    result: list[EvidenceBlock] = []
    decisions: list[AssemblyDecision] = []
    consumed: set[int] = set()
    reconstructed = 0

    for i, block in enumerate(blocks):
        if i in consumed:
            continue
        if block.role is not role:
            result.append(block)
            continue
        members = [
            j
            for j in range(i, len(blocks))
            if j not in consumed and blocks[j].role is role and _key(blocks[j]) == _key(block)
        ]
        if len(members) > 1 and reconstructed < cap:
            merged = _merge([blocks[j] for j in members], is_table=role is ChunkType.TABLE)
            result.append(merged)
            consumed.update(members)
            reconstructed += 1
            decisions.append(
                AssemblyDecision(
                    stage="reconstruction",
                    action=f"reconstructed_{role.value}",
                    detail=f"merged {len(members)} pieces of a split {role.value}",
                    chunk_id=str(merged.chunk.id),
                )
            )
        else:
            result.append(block)
            consumed.add(i)
    return result, reconstructed, decisions


def reconstruct_tables(
    blocks: list[EvidenceBlock], *, max_tables: int
) -> tuple[list[EvidenceBlock], int, list[AssemblyDecision]]:
    return _reconstruct(blocks, role=ChunkType.TABLE, cap=max_tables)


def reconstruct_lists(
    blocks: list[EvidenceBlock], *, max_lists: int
) -> tuple[list[EvidenceBlock], int, list[AssemblyDecision]]:
    return _reconstruct(blocks, role=ChunkType.LIST, cap=max_lists)

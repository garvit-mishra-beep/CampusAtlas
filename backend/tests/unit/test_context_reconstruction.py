"""Table & list reconstruction (brief §5, §6)."""

from __future__ import annotations

import uuid

from app.context.reconstruction import (
    reconstruct_lists,
    reconstruct_tables,
    render_list,
    render_table,
)
from app.models.enums import ChunkType

from tests.context_fixtures import make_block


def _table(rows, *, version, section="2", index=0):
    struct = {
        "type": "table",
        "caption": "Fees",
        "headers": ["Item", "Amount"],
        "rows": rows,
        "num_rows": len(rows),
        "num_cols": 2,
    }
    return make_block(
        role=ChunkType.TABLE,
        version_id=version,
        section_path=section,
        chunk_index=index,
        structured=struct,
        content=render_table(struct),
    )


def test_render_table_and_list() -> None:
    assert render_table({"headers": ["A", "B"], "rows": [["1", "2"]]}) == "A | B\n1 | 2"
    assert render_list({"ordered": True, "items": [{"text": "x", "children": []}]}) == "1. x"


def test_split_table_pieces_are_merged() -> None:
    version = uuid.uuid4()
    a = _table([["Tuition", "100"]], version=version, index=0)
    b = _table([["Hostel", "50"]], version=version, index=1)
    blocks, count, decisions = reconstruct_tables([a, b], max_tables=10)
    assert count == 1
    assert len(blocks) == 1
    merged = blocks[0]
    # The merged rows live in the block's rendered text (the chunk is never mutated).
    assert "Tuition | 100" in merged.text and "Hostel | 50" in merged.text
    assert merged.merged_chunk_ids == [str(b.chunk.id)]
    assert decisions


def test_tables_in_different_sections_are_not_merged() -> None:
    version = uuid.uuid4()
    a = _table([["x", "1"]], version=version, section="2")
    b = _table([["y", "2"]], version=version, section="3")
    blocks, count, _ = reconstruct_tables([a, b], max_tables=10)
    assert count == 0
    assert len(blocks) == 2


def test_reconstruction_cap_is_respected() -> None:
    v1, v2 = uuid.uuid4(), uuid.uuid4()
    blocks = [
        _table([["a", "1"]], version=v1, section="1", index=0),
        _table([["b", "2"]], version=v1, section="1", index=1),
        _table([["c", "3"]], version=v2, section="1", index=0),
        _table([["d", "4"]], version=v2, section="1", index=1),
    ]
    _out, count, _ = reconstruct_tables(blocks, max_tables=1)
    assert count == 1  # only the first split table reconstructed


def test_split_list_pieces_are_merged() -> None:
    version = uuid.uuid4()

    def lst(items, index):
        struct = {"type": "list", "ordered": False, "items": items}
        return make_block(
            role=ChunkType.LIST,
            version_id=version,
            section_path="4",
            chunk_index=index,
            structured=struct,
            content=render_list(struct),
        )

    a = lst([{"text": "first", "children": []}], 0)
    b = lst([{"text": "second", "children": []}], 1)
    blocks, count, _ = reconstruct_lists([a, b], max_lists=10)
    assert count == 1
    assert "first" in blocks[0].text and "second" in blocks[0].text
    assert blocks[0].merged_chunk_ids == [str(b.chunk.id)]

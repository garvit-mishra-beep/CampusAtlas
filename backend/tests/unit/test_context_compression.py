"""Lossless compression (brief §8)."""

from __future__ import annotations

import uuid

from app.context.compression import compress
from app.models.enums import ChunkType

from tests.context_fixtures import make_block


def test_disabled_is_a_noop() -> None:
    blocks = [make_block(content="a"), make_block(content="b")]
    out, count, decisions = compress(blocks, merge_adjacent=False)
    assert out == blocks
    assert count == 0
    assert decisions == []


def test_consecutive_same_version_chunks_merge_verbatim() -> None:
    v = uuid.uuid4()
    a = make_block(content="first para", version_id=v, chunk_index=0)
    b = make_block(content="second para", version_id=v, chunk_index=1)
    out, count, _ = compress([a, b], merge_adjacent=True)
    assert len(out) == 1
    assert out[0].text == "first para\n\nsecond para"  # verbatim, nothing rewritten
    assert count == 1
    assert out[0].merged_chunk_ids == [str(b.chunk.id)]


def test_non_consecutive_chunks_are_not_merged() -> None:
    v = uuid.uuid4()
    a = make_block(content="a", version_id=v, chunk_index=0)
    b = make_block(content="b", version_id=v, chunk_index=5)  # gap
    out, count, _ = compress([a, b], merge_adjacent=True)
    assert len(out) == 2
    assert count == 0


def test_tables_are_never_merged() -> None:
    v = uuid.uuid4()
    a = make_block(role=ChunkType.TABLE, version_id=v, chunk_index=0)
    b = make_block(role=ChunkType.TABLE, version_id=v, chunk_index=1)
    out, count, _ = compress([a, b], merge_adjacent=True)
    assert len(out) == 2
    assert count == 0

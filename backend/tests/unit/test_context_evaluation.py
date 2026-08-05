"""Context evaluation harness (brief §24) — no LLM."""

from __future__ import annotations

from types import SimpleNamespace

from app.context.evaluation import evaluate_context
from app.context.types import AssemblyTimings, ContextPackage
from app.models.enums import ChunkType

from tests.context_fixtures import make_block


def _package(blocks, *, retrieved_count=None, removed=0, compressed=0) -> ContextPackage:
    return ContextPackage(
        query="q",
        blocks=blocks,
        token_count=sum(b.token_count for b in blocks),
        token_budget=1000,
        confidence=0.7,
        sufficient=bool(blocks),
        trace=[],
        timings=AssemblyTimings(),
        rerank=SimpleNamespace(),  # type: ignore[arg-type] - evaluation never reads it
        retrieved_count=retrieved_count if retrieved_count is not None else len(blocks),
        removed_count=removed,
        compressed_count=compressed,
    )


def test_completeness_and_citation_preservation() -> None:
    b1 = make_block(content="a")
    b2 = make_block(content="b")
    pkg = _package([b1, b2])
    report = evaluate_context(pkg, retrieved_ids={str(b1.chunk_id), str(b2.chunk_id)})
    assert report.completeness == 1.0
    assert report.citation_preservation == 1.0
    assert report.hierarchy_preservation
    assert report.rule_exception_preservation


def test_completeness_reflects_dropped_evidence() -> None:
    kept = make_block(content="a")
    pkg = _package([kept], retrieved_count=2)
    dropped_id = "deadbeef"
    report = evaluate_context(pkg, retrieved_ids={str(kept.chunk_id), dropped_id})
    assert report.completeness == 0.5


def test_table_and_list_integrity() -> None:
    good_table = make_block(
        role=ChunkType.TABLE, structured={"type": "table", "rows": [["1", "2"]]}
    )
    assert evaluate_context(_package([good_table]), retrieved_ids=set()).table_integrity

    bad_table = make_block(role=ChunkType.TABLE, structured={"type": "table", "rows": []})
    assert not evaluate_context(_package([bad_table]), retrieved_ids=set()).table_integrity


def test_grouped_blocks_kept_contiguous_pass_hierarchy() -> None:
    a = make_block(content="rule", group_id=1)
    b = make_block(content="exc", group_id=1)
    c = make_block(content="other")
    assert evaluate_context(_package([a, b, c]), retrieved_ids=set()).hierarchy_preservation


def test_interleaved_group_fails_hierarchy() -> None:
    a = make_block(content="rule", group_id=1)
    c = make_block(content="other")
    b = make_block(content="exc", group_id=1)
    # group 1 is split by `other` → not contiguous
    assert not evaluate_context(_package([a, c, b]), retrieved_ids=set()).hierarchy_preservation

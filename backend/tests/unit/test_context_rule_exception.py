"""Rule–exception grouping — the mandatory invariant (brief §4)."""

from __future__ import annotations

import uuid

from app.context.rule_exception import group_rule_exceptions
from app.models.enums import ChunkType

from tests.context_fixtures import make_block


def test_rule_and_exception_in_a_section_are_grouped() -> None:
    version = uuid.uuid4()
    rule = make_block(role=ChunkType.RULE, version_id=version, section_path="1", content="must")
    exc = make_block(
        role=ChunkType.EXCEPTION, version_id=version, section_path="1", content="except"
    )
    decisions = group_rule_exceptions([rule, exc])
    assert rule.group_id is not None
    assert rule.group_id == exc.group_id
    assert decisions


def test_lone_rule_is_not_grouped() -> None:
    rule = make_block(role=ChunkType.RULE, content="must")
    other = make_block(role=ChunkType.PARAGRAPH, content="text")
    group_rule_exceptions([rule, other])
    assert rule.group_id is None


def test_definition_joins_the_group_when_an_exception_is_present() -> None:
    version = uuid.uuid4()
    defn = make_block(
        role=ChunkType.DEFINITION, version_id=version, section_path="5", content="means"
    )
    exc = make_block(
        role=ChunkType.EXCEPTION, version_id=version, section_path="5", content="unless"
    )
    group_rule_exceptions([defn, exc])
    assert defn.group_id is not None
    assert defn.group_id == exc.group_id


def test_groups_in_different_sections_get_distinct_ids() -> None:
    v = uuid.uuid4()
    r1 = make_block(role=ChunkType.RULE, version_id=v, section_path="1")
    e1 = make_block(role=ChunkType.EXCEPTION, version_id=v, section_path="1")
    r2 = make_block(role=ChunkType.RULE, version_id=v, section_path="2")
    e2 = make_block(role=ChunkType.EXCEPTION, version_id=v, section_path="2")
    group_rule_exceptions([r1, e1, r2, e2])
    assert r1.group_id == e1.group_id
    assert r2.group_id == e2.group_id
    assert r1.group_id != r2.group_id

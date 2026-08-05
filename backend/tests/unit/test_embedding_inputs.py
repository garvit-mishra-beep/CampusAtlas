"""What gets embedded, and how staleness is decided (brief §8, ADR-006)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

from app.embedding.inputs import embedding_checksum, embedding_input, is_stale
from app.models.enums import LifecycleStatus

from tests.embedding_fixtures import make_chunk

_DOC = SimpleNamespace(
    id=uuid.uuid4(),
    institution_id=uuid.uuid4(),
    department="Registrar",
    language="en",
    priority_tier=2,
)
_VER = SimpleNamespace(
    id=uuid.uuid4(),
    effective_date=datetime(2026, 1, 1, tzinfo=UTC),
    lifecycle_status=LifecycleStatus.DRAFT,
)


def _chunk(**kwargs):
    return make_chunk(document=_DOC, version=_VER, index=0, **kwargs)


# --- embedding input --------------------------------------------------------


def test_embedding_input_prepends_heading_path() -> None:
    chunk = _chunk(content="Body text.", heading_path=["Regulations", "Attendance"])
    assert embedding_input(chunk) == "Regulations > Attendance\n\nBody text."


def test_embedding_input_without_heading_path_is_content() -> None:
    assert embedding_input(_chunk(content="Body text.", heading_path=[])) == "Body text."


def test_checksum_is_content_derived_and_stable() -> None:
    text = "Regulations > Attendance\n\nBody."
    assert embedding_checksum(text) == embedding_checksum(text)
    assert len(embedding_checksum(text)) == 64
    assert embedding_checksum(text) != embedding_checksum(text + " ")


def test_same_body_different_hierarchy_embeds_differently() -> None:
    """Two chunks with identical content but different ancestry are NOT
    interchangeable — this is why reuse keys on the embedding checksum."""
    a = _chunk(content="Same body.", heading_path=["Chapter 1"])
    b = _chunk(content="Same body.", heading_path=["Chapter 2"])
    assert a.content_hash == b.content_hash
    assert embedding_checksum(embedding_input(a)) != embedding_checksum(embedding_input(b))


# --- staleness --------------------------------------------------------------


def test_never_embedded_is_stale() -> None:
    assert is_stale(_chunk(), model="fake-model", version="1") is True


def test_freshly_embedded_is_not_stale() -> None:
    chunk = _chunk(embedded=True)
    assert is_stale(chunk, model="fake-model", version="1") is False


def test_model_change_makes_corpus_stale() -> None:
    """ADR-006's upgrade path: change the model, everything re-indexes. No
    backfill script, no manual flag."""
    chunk = _chunk(embedded=True)
    assert is_stale(chunk, model="different-model", version="1") is True


def test_version_bump_makes_corpus_stale() -> None:
    chunk = _chunk(embedded=True)
    assert is_stale(chunk, model="fake-model", version="2") is True


def test_content_change_makes_chunk_stale() -> None:
    chunk = _chunk(embedded=True)
    chunk.content = "The clause was amended."
    assert is_stale(chunk, model="fake-model", version="1") is True


def test_missing_checksum_is_stale() -> None:
    chunk = _chunk(embedded=True)
    chunk.embedding_checksum = None
    assert is_stale(chunk, model="fake-model", version="1") is True

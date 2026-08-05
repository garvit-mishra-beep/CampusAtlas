"""MetadataFilter + MetadataFilterService (brief §5, §8)."""

from __future__ import annotations

from app.models.enums import SourceType
from app.retrieval.types import MetadataFilter
from app.services.metadata_filter_service import MetadataFilterService


def test_modelled_fields_only_includes_set_filters() -> None:
    f = MetadataFilter(department="Registrar", language="en")
    assert f.modelled_fields() == {"department": "Registrar", "language": "en"}


def test_document_type_serializes_to_its_value() -> None:
    f = MetadataFilter(document_type=SourceType.CIRCULAR)
    assert f.modelled_fields() == {"document_type": "circular"}


def test_reserved_fields_are_reported_not_applied() -> None:
    f = MetadataFilter(academic_year="2025-26", campus="North")
    assert f.modelled_fields() == {}
    assert set(f.reserved_fields()) == {"academic_year", "campus"}


def test_service_describe_returns_applied_and_reserved() -> None:
    f = MetadataFilter(department="CSE", campus="Main")
    applied, reserved = MetadataFilterService().describe(f)
    assert applied == {"department": "CSE"}
    assert reserved == ["campus"]


def test_service_describe_empty_filter() -> None:
    applied, reserved = MetadataFilterService().describe(MetadataFilter())
    assert applied == {}
    assert reserved == []

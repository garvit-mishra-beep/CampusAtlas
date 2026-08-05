"""Golden dataset — generation, versioning, checksum, poisoning guard (brief §2, §23)."""

from __future__ import annotations

import pytest
from app.evaluation.errors import DatasetError
from app.evaluation.golden import GoldenDataset, generate_golden_dataset


def test_generation_is_deterministic_and_sized() -> None:
    a = generate_golden_dataset(120, seed=7)
    b = generate_golden_dataset(120, seed=7)
    assert len(a.cases) == 120
    assert a.checksum == b.checksum  # reproducible


def test_covers_categories_languages_and_unknowns() -> None:
    ds = generate_golden_dataset(200, seed=1)
    categories = {c.category for c in ds.cases}
    languages = {c.language for c in ds.cases}
    assert "attendance" in categories and "fees" in categories
    assert {"en", "hi", "hinglish"} <= languages
    assert any(not c.should_answer for c in ds.cases)  # unknown questions present


def test_roundtrip_json_preserves_checksum() -> None:
    ds = generate_golden_dataset(30, seed=3, name="t", version="v9")
    loaded = GoldenDataset.from_json(ds.to_json())
    assert loaded.checksum == ds.checksum
    assert loaded.name == "t"
    assert loaded.version == "v9"


def test_tampered_checksum_is_rejected() -> None:
    ds = generate_golden_dataset(5, seed=1)
    raw = ds.to_json().replace(ds.checksum, "0" * 64)
    with pytest.raises(DatasetError, match="checksum mismatch"):
        GoldenDataset.from_json(raw)


def test_malformed_dataset_is_rejected() -> None:
    with pytest.raises(DatasetError):
        GoldenDataset.from_json('{"name": "x"}')  # no cases

"""GoldenDatasetService — build / load / validate golden datasets (brief §2, §23)."""

from __future__ import annotations

from app.evaluation.golden import GoldenDataset, generate_golden_dataset


class GoldenDatasetService:
    def generate(
        self, size: int, *, seed: int = 0, name: str = "synthetic", version: str = "synthetic-v1"
    ) -> GoldenDataset:
        return generate_golden_dataset(size, seed=seed, name=name, version=version)

    def load(self, raw_json: str) -> GoldenDataset:
        """Load + validate a curated dataset (checksum-verified, poisoning guard)."""
        return GoldenDataset.from_json(raw_json)

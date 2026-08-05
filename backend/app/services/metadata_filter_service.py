"""MetadataFilterService — describes the composable metadata predicate (brief §5).

The predicate itself is applied in-query (build_governed_select). This service
owns the *policy* view of it: which filters map to real columns, and which were
requested but are not yet modelled (academic_year, campus — reserved). It exists
so explainability (brief §8) can report exactly which filters were applied and
which were ignored, and so a reserved filter is surfaced rather than silently
dropped.
"""

from __future__ import annotations

from app.core.logging import get_logger
from app.retrieval.types import MetadataFilter

_logger = get_logger(__name__)


class MetadataFilterService:
    def describe(self, filters: MetadataFilter) -> tuple[dict[str, object], list[str]]:
        """Return (applied_filters, reserved_ignored) for explainability."""
        applied = filters.modelled_fields()
        reserved = filters.reserved_fields()
        if reserved:
            # Never silently ignore a filter — surface it (docs deviation:
            # academic_year/campus are not in docs/04's schema yet).
            _logger.warning(
                "metadata filters requested but not yet modelled; ignored",
                extra={"reserved_filters": reserved},
            )
        return applied, reserved

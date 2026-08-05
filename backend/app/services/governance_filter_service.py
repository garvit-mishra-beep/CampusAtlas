"""GovernanceFilterService — the mandatory governance predicate (brief §4).

Governance is not a stage that can be skipped; it is baked into every retrieval
query (see app.repositories.retrieval.build_governed_select). This service's job
is to *resolve* the governance inputs — the requesting institution and the
effective-date cutoff — into the `RetrievalFilterSpec` every leg must use, and to
refuse a request that lacks an institution (there is no default tenant).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.retrieval.errors import InvalidRetrievalRequestError
from app.retrieval.types import RetrievalFilterSpec, RetrievalRequest

_NIL_UUID = uuid.UUID(int=0)


class GovernanceFilterService:
    def resolve(self, request: RetrievalRequest) -> RetrievalFilterSpec:
        if request.institution_id == _NIL_UUID:
            raise InvalidRetrievalRequestError(
                "institution_id is required — governance isolation has no default tenant."
            )
        return RetrievalFilterSpec(
            institution_id=request.institution_id,
            as_of=request.as_of or datetime.now(UTC),
            metadata=request.filters,
        )

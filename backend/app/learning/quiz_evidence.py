"""Evidence retrieval for the Quiz Orchestrator.

Reuses the existing retrieval → rerank → context-assembly pipeline unchanged, and
adapts its `ContextPackage` into a small `QuizEvidence` value the orchestrator can
work with (and tests can fake). Retrieval is never bypassed: no evidence → no quiz.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from app.context.types import Citation, ContextPackage, ContextRequest
from app.reranking.types import RerankRequest
from app.retrieval.types import MetadataFilter, RetrievalRequest

if TYPE_CHECKING:  # avoid importing heavy service/redis types at module load
    from redis.asyncio import Redis

    from app.core.config import Settings
    from app.embedding.provider import EmbeddingProvider
    from app.reranking.provider import CrossEncoderProvider


@dataclass(frozen=True, slots=True)
class QuizEvidence:
    """The grounded evidence a quiz is built from — the numbered blocks and the
    citation(s) backing each block."""

    block_texts: list[str]
    block_citations: list[list[Citation]]
    sufficient: bool

    def citation_for(self, marker: int) -> Citation | None:
        """Primary citation for a 1-based block marker, or None if out of range."""
        if 1 <= marker <= len(self.block_citations) and self.block_citations[marker - 1]:
            return self.block_citations[marker - 1][0]
        return None

    @property
    def document_version_ids(self) -> list[str]:
        ids = {c.document_version_id for cites in self.block_citations for c in cites}
        return sorted(ids)


def evidence_from_package(package: ContextPackage) -> QuizEvidence:
    return QuizEvidence(
        block_texts=[b.text for b in package.blocks],
        block_citations=[list(b.citations) for b in package.blocks],
        sufficient=package.sufficient and bool(package.blocks),
    )


class EvidenceRetriever(Protocol):
    async def retrieve(
        self,
        *,
        topic: str,
        institution_id: uuid.UUID,
        department: str | None = None,
        language: str | None = None,
    ) -> QuizEvidence: ...


class ContextEvidenceRetriever:
    """Default retriever — the real retrieval → rerank → context pipeline."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        settings: Settings,
        embedding_provider: EmbeddingProvider,
        reranker_provider: CrossEncoderProvider,
        redis: Redis | None = None,
    ) -> None:
        from app.services.context_assembly_service import ContextAssemblyService

        self._assembly = ContextAssemblyService(
            session,
            settings=settings,
            embedding_provider=embedding_provider,
            reranker_provider=reranker_provider,
            redis=redis,
        )

    async def retrieve(
        self,
        *,
        topic: str,
        institution_id: uuid.UUID,
        department: str | None = None,
        language: str | None = None,
    ) -> QuizEvidence:
        retrieval = RetrievalRequest(
            query=topic,
            institution_id=institution_id,
            filters=MetadataFilter(department=department, language=language),
        )
        context = ContextRequest(rerank=RerankRequest(retrieval=retrieval))
        package = await self._assembly.build(context)
        return evidence_from_package(package)

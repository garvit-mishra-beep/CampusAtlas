"""The embedding provider abstraction — business logic depends on THIS.

`EmbeddingProvider` is the seam ADR-006's upgrade/rollback strategy rests on:
the only concrete implementation this phase ships is `BGEM3Provider`, but the
planner, batcher, validator, indexer and worker are all typed against this
interface. Swapping models is an adapter change plus a re-index, nothing else.

A provider embeds a *batch* of texts. There is no single-text method on purpose —
one-at-a-time embedding is the performance mistake this design forecloses
(brief §3, §19).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class EmbeddingResult:
    """One chunk's representations, produced in a single model pass.

    `sparse` is a `{term_id: weight}` mapping over the model's vocabulary — the
    shape `sparsevec` stores and the shape validation reasons about.
    """

    dense: list[float]
    sparse: dict[int, float] = field(default_factory=dict)
    token_count: int = 0


class EmbeddingProvider(ABC):
    """Produces dense + sparse representations. Stateless and replaceable."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Stable model identifier, persisted per chunk (e.g. "BAAI/bge-m3")."""

    @property
    @abstractmethod
    def version(self) -> str:
        """Embedding-contract version, persisted per chunk. Bumping it makes the
        whole corpus stale and triggers a re-index (ADR-006)."""

    @property
    @abstractmethod
    def dense_dim(self) -> int:
        """Dimension of the dense vector. The schema commits to this."""

    @property
    @abstractmethod
    def sparse_dim(self) -> int:
        """Size of the sparse vocabulary space."""

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        """Embed `texts` in one pass, returning one result per input, in order.

        Raises `app.embedding.errors.EmbeddingGenerationError` on failure —
        never a bare library exception, so callers classify uniformly.
        """

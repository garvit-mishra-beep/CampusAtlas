"""Embedding service abstraction."""

from abc import ABC, abstractmethod
from typing import List, Union


class BaseEmbedding(ABC):
    """Abstract base class for embedding services."""

    @abstractmethod
    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """
        Embed a list of texts.

        Args:
            texts: List of text strings.

        Returns:
            List of embedding vectors (list of floats).
        """
        pass

    @abstractmethod
    async def embed_query(self, text: str) -> List[float]:
        """
        Embed a single query text.

        Args:
            text: Query string.

        Returns:
            Embedding vector.
        """
        pass

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Dimension of the embedding vectors."""
        pass
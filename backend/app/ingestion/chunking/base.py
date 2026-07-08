"""Base chunker interface."""

from abc import ABC, abstractmethod
from typing import List, Optional

from .models import Chunk


class BaseChunker(ABC):
    """Abstract base class for chunking strategies."""

    @abstractmethod
    async def chunk(
        self,
        text: str,
        document_id: str,
        document_name: str,
        metadata: dict,
    ) -> List[Chunk]:
        """
        Chunk text into pieces.

        Args:
            text: The text to chunk.
            document_id: ID of the source document.
            document_name: Name/filename of the source document.
            metadata: Additional metadata (page numbers, section headings, etc.)

        Returns:
            List of Chunk objects.
        """
        pass
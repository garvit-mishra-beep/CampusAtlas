"""Vector store abstraction."""

from abc import ABC, abstractmethod
from typing import List, Dict, Any


class BaseVectorStore(ABC):
    """Abstract base class for vector stores."""

    @abstractmethod
    async def ensure_collection(self, collection_name: str, vector_size: int):
        """Ensure the collection exists with proper configuration."""
        pass

    @abstractmethod
    async def upsert(
        self,
        collection_name: str,
        points: List[Dict[str, Any]],
    ):
        """Insert or update points in the collection."""
        pass

    @abstractmethod
    async def get_collection_info(self, collection_name: str) -> dict:
        """Get information about a collection."""
        pass
"""Qdrant vector store implementation."""

import logging
from typing import List, Dict, Any, Optional

from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from qdrant_client.http.models import PointStruct, VectorParams, Distance

from app.core.config import settings

logger = logging.getLogger(__name__)


class QdrantVectorStore:
    """Interface to Qdrant vector database."""

    def __init__(
        self,
        collection_name: str = "campusatlas_documents",
        vector_size: int = 1024,  # BAAI/bge-large-en-v1.5 output size
        distance: Distance = Distance.COSINE,
    ):
        self.collection_name = collection_name
        self.vector_size = vector_size
        self.distance = distance
        self.client = QdrantClient(url=settings.QDRANT_URL)
        self._ensure_collection_exists()

    def _ensure_collection_exists(self):
        """Create collection if it doesn't exist."""
        try:
            self.client.get_collection(self.collection_name)
            logger.info(f"Collection '{self.collection_name}' already exists")
        except Exception:
            # Collection does not exist, create it
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=self.distance,
                ),
            )
            logger.info(f"Created collection '{self.collection_name}'")

    async def upsert_vectors(
        self,
        vectors: List[List[float]],
        payloads: List[Dict[str, Any]],
        ids: Optional[List[str]] = None,
    ) -> List[str]:
        """
        Insert or update vectors with payload.

        Args:
            vectors: List of embedding vectors.
            payloads: List of payload dictionaries.
            ids: Optional list of point IDs; if not provided, generate UUIDs.

        Returns:
            List of point IDs used.
        """
        if not vectors:
            return []

        if len(vectors) != len(payloads):
            raise ValueError("Vectors and payloads must have same length")

        if ids is None:
            import uuid

            ids = [str(uuid.uuid4()) for _ in range(len(vectors))]
        elif len(ids) != len(vectors):
            raise ValueError("IDs length must match vectors length")

        points = []
        for vec, payload, point_id in zip(vectors, payloads, ids):
            point = PointStruct(
                id=point_id,
                vector=vec,
                payload=payload,
            )
            points.append(point)

        try:
            operation_info = self.client.upsert(
                collection_name=self.collection_name,
                points=points,
                wait=True,
            )
            logger.info(
                f"Upserted {len(points)} vectors to {self.collection_name}: {operation_info}"
            )
            return ids
        except Exception as e:
            logger.error(f"Failed to upsert vectors: {e}")
            raise

    async def search(
        self,
        query_vector: List[float],
        limit: int = 5,
        filter: Optional[dict] = None,
    ) -> List[dict]:
        """
        Search for similar vectors.

        Args:
            query_vector: Query embedding.
            limit: Maximum results.
            filter: Optional filter dict.

        Returns:
            List of matching records with score and payload.
        """
        try:
            hits = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_vector,
                limit=limit,
                query_filter=filter,
                with_payload=True,
                with_vectors=False,
            )
            results = []
            for hit in hits:
                results.append(
                    {
                        "id": str(hit.id),
                        "score": hit.score,
                        "payload": hit.payload,
                    }
                )
            return results
        except Exception as e:
            logger.error(f"Search failed: {e}")
            raise
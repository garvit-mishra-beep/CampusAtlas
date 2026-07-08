"""Dense retrieval using sentence transformers."""

import logging
from typing import List, Tuple

from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from app.core.config import settings
from app.ingestion.embeddings.sentence_transformer import SentenceTransformerEmbedding

logger = logging.getLogger(__name__)


class DenseRetriever:
    """Dense retrieval using Qdrant and sentence transformers."""

    def __init__(self, collection_name: str = "campusatlas_documents", qdrant_client: QdrantClient | None = None):
        self.collection_name = collection_name
        self.client = qdrant_client or QdrantClient(url=settings.QDRANT_URL)
        self.embedder = SentenceTransformerEmbedding()
        self.vector_size = self.embedder.dimension

    def search(
        self,
        query: str,
        limit: int = 20,
        filter: dict | None = None,
    ) -> List[tuple[str, float]]:
        """
        Search for similar vectors.

        Args:
            query: The query text.
            limit: Maximum number of results.
            filter: Optional Qdrant filter (dict).

        Returns:
            List of (point_id, score) tuples.
        """
        # Generate query embedding
        query_vector = self.embedder.embed_query(query)

        # Prepare filter if provided
        qdrant_filter = None
        if filter:
            # Convert dict to Qdrant Filter (simplified for now)
            # We assume filter is a dict with keys matching payload fields.
            # For simplicity, we'll implement a basic conversion.
            # In practice, we'd use models.FieldCondition, etc.
            # But for now, we'll pass the dict as is and let Qdrant handle it?
            # Actually, the Qdrant client expects a models.Filter object.
            # We'll implement a simple conversion for equality filters.
            conditions = []
            for key, value in filter.items():
                condition = rest.FieldCondition(
                    key=key,
                    match=rest.MatchValue(value=value),
                )
                conditions.append(condition)
            if conditions:
                qdrant_filter = rest.Filter(must=conditions)

        # Perform search
        search_result = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=limit,
            query_filter=qdrant_filter,
            with_payload=False,  # we only need the id and score for now
            with_vectors=False,
        )

        # Extract results
        results = []
        for point in search_result.points:
            results.append((str(point.id), point.score))

        return results
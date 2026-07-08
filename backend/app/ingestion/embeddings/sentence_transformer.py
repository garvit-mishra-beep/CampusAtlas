"""SentenceTransformer embedding implementation."""

import logging
from typing import List

from sentence_transformers import SentenceTransformer

from .base import BaseEmbedding

logger = logging.getLogger(__name__)


class SentenceTransformerEmbedding(BaseEmbedding):
    """Embedding using sentence-transformers library."""

    def __init__(self, model_name: str = "BAAI/bge-large-en-v1.5"):
        """
        Initialize the embedding model.

        Args:
            model_name: Name or path of the SentenceTransformer model.
        """
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self._dimension = self.model.get_sentence_embedding_dimension()
        logger.info(f"Loaded embedding model: {model_name} (dim={self._dimension})")

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """
        Embed multiple texts.

        Args:
            texts: List of text strings.

        Returns:
            List of embedding vectors.
        """
        try:
            # Encode returns numpy array; convert to list of lists
            embeddings = self.model.encode(
                texts,
                batch_size=32,
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=True,  # normalize for cosine similarity
            )
            return embeddings.tolist()
        except Exception as e:
            logger.error(f"Failed to embed texts: {e}")
            raise

    def embed_query(self, text: str) -> List[float]:
        """
        Embed a single query.

        Args:
            text: Query string.

        Returns:
            Embedding vector.
        """
        embeddings = self.embed_texts([text])
        return embeddings[0]

    @property
    def dimension(self) -> int:
        """Embedding vector dimension."""
        return self._dimension
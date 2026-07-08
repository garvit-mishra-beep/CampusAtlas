"""Sparse retrieval using BM25."""

import logging
import math
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict

from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from app.core.config import settings

logger = logging.getLogger(__name__)


class SparseRetriever:
    """
    Sparse retrieval using BM25 over the chunk text stored in Qdrant payload.
    This implementation precomputes IDF and average document length from the entire corpus
    and allows filtering at retrieval time via Qdrant.
    """

    def __init__(
        self,
        collection_name: str = "campusatlas_documents",
        qdrant_url: Optional[str] = None,
        qdrant_client: QdrantClient | None = None,
    ):
        """
        Initialize the sparse retriever by loading all documents from Qdrant
        to compute corpus-level statistics (IDF, avg doc len).

        Args:
            collection_name: Name of the Qdrant collection.
            qdrant_url: URL of the Qdrant instance. If None, uses settings.
            qdrant_client: Optional pre-configured QdrantClient instance.
        """
        self.collection_name = collection_name
        self.qdrant_url = qdrant_url or settings.QDRANT_URL

        # Initialize Qdrant client
        self.client = qdrant_client or QdrantClient(url=self.qdrant_url)

        # Storage: mapping from point_id (string) to text and payload
        self.id_to_text: dict[str, str] = {}
        self.id_to_payload: dict[str, dict[str, any]] = {}
        self.all_ids: list[str] = []  # list of all point IDs in the corpus

        # Corpus-level statistics for BM25
        self.doc_count: int = 0
        self.total_doc_length: int = 0
        self.avg_doc_len: float = 0.0
        self.idf: dict[str, float] = defaultdict(float)  # term -> idf

        self._load_corpus_statistics()

        logger.info(
            f"Loaded {self.doc_count} documents for sparse retrieval."
        )

    def _load_corpus_statistics(self) -> None:
        """Load all points from the Qdrant collection to compute corpus statistics."""
        offset = None
        limit = 1000  # batch size
        term_freq = defaultdict(int)  # term -> number of documents containing the term
        doc_lengths = []

        while True:
            result, next_offset = self.client.scroll(
                collection_name=self.collection_name,
                limit=limit,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            for point in result:
                point_id = str(point.id)
                payload = point.payload
                text = payload.get("text", "")
                self.id_to_text[point_id] = text
                self.id_to_payload[point_id] = payload
                self.all_ids.append(point_id)

                # Tokenize the text (lowercase, split by whitespace)
                tokens = text.lower().split()
                # Update document length
                doc_len = len(tokens)
                self.total_doc_length += doc_len
                doc_lengths.append(doc_len)

                # Update term frequency (for IDF: count documents containing the term)
                unique_terms = set(tokens)
                for term in unique_terms:
                    term_freq[term] += 1

            if next_offset is None:
                break
            offset = next_offset

        self.doc_count = len(self.all_ids)
        if self.doc_count > 0:
            self.avg_doc_len = self.total_doc_length / self.doc_count
            # Compute IDF for each term: idf = log((N - df + 0.5) / (df + 0.5) + 1)
            for term, df in term_freq.items():
                self.idf[term] = math.log(
                    (self.doc_count - df + 0.5) / (df + 0.5) + 1.0
                )
        else:
            self.avg_doc_len = 0.0

        logger.info(
            f"Loaded {self.doc_count} documents for sparse retrieval."
        )

    def _compute_bm25_score(
        self, tokenized_query: list[str], tokenized_text: list[str]
    ) -> float:
        """
        Compute BM25 score for a query against a document.

        Args:
            tokenized_query: Query tokens (lowercase, split).
            tokenized_text: Document tokens (lowercase, split).

        Returns:
            BM25 score.
        """
        if not tokenized_query or not tokenized_text:
            return 0.0

        # Term frequencies in the document
        freq = defaultdict(int)
        for term in tokenized_text:
            freq[term] += 1

        doc_len = len(tokenized_text)
        k1 = 1.5
        b = 0.75
        score = 0.0

        for term in tokenized_query:
            if term in freq:
                # Get IDF for the term (if term not in corpus, IDF is 0)
                idf = self.idf.get(term, 0.0)
                numerator = idf * freq[term] * (k1 + 1)
                denominator = freq[term] + k1 * (1 - b + b * (doc_len / self.avg_doc_len))
                score += numerator / denominator
        return score

    def search(
        self,
        query: str,
        limit: int = 10,
        filter: Optional[dict] = None,
    ) -> List[Tuple[str, float, dict[str, any]]]:
        """
        Search for relevant documents using BM25 with optional filtering.

        Args:
            query: The query text.
            limit: Maximum number of results to return.
            filter: Optional Qdrant filter (dict) to apply at retrieval time.

        Returns:
            List of tuples (doc_id, score, payload) sorted by BM25 score descending.
        """
        # Tokenize the query
        tokenized_query = query.lower().split()

        # Determine which document IDs to consider
        if filter is None:
            candidate_ids = self.all_ids
        else:
            # Convert dict to Qdrant Filter
            conditions = []
            for key, value in filter.items():
                condition = rest.FieldCondition(
                    key=key,
                    match=rest.MatchValue(value=value),
                )
                conditions.append(condition)
            qdrant_filter = rest.Filter(must=conditions) if conditions else None

            # Use Qdrant scroll to get IDs matching the filter
            candidate_ids = []
            offset = None
            while True:
                result, next_offset = self.client.scroll(
                    collection_name=self.collection_name,
                    limit=1000,  # batch size
                    offset=offset,
                    with_payload=False,  # we don't need payload for ID extraction
                    with_vectors=False,
                    scroll_filter=qdrant_filter,
                )
                for point in result:
                    candidate_ids.append(str(point.id))
                if next_offset is None:
                    break
                offset = next_offset

        # Compute scores for each candidate document
        results = []
        for doc_id in candidate_ids:
            text = self.id_to_text.get(doc_id, "")
            if not text:
                # Skip if text is missing (should not happen)
                continue
            tokenized_text = text.lower().split()
            score = self._compute_bm25_score(tokenized_query, tokenized_text)
            payload = self.id_to_payload.get(doc_id, {})
            results.append((doc_id, score, payload))

        # Sort by score descending and return top `limit`
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:limit]
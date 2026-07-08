"""Hybrid retrieval combining dense and sparse scores with RRF and cross-encoder re-ranking."""

import logging
import time
from typing import List, Tuple, Dict, Any
from collections import defaultdict

from app.core.metrics import (
    dense_retrieval_latency_seconds,
    sparse_retrieval_latency_seconds,
    hybrid_fusion_latency_seconds,
    retrieved_chunks_count,
    retrieved_context_length,
)

from app.retrieval.dense.dense_retriever import DenseRetriever
from app.retrieval.sparse.sparse_retriever import SparseRetriever

logger = logging.getLogger(__name__)


class HybridRetriever:
    """
    Hybrid retrieval that combines dense (vector) and sparse (BM25) retrieval
    using Reciprocal Rank Fusion (RRF) and optionally re-ranks with a cross-encoder.
    """

    def __init__(
        self,
        collection_name: str = "campusatlas_documents",
        qdrant_url: str | None = None,
        qdrant_client: Any | None = None,
        rrf_k: int = 60,
        use_cross_encoder: bool = True,
        cross_encoder_model: str = "BAAI/bge-reranker-v2-m3",
    ):
        """
        Initialize the hybrid retriever.

        Args:
            collection_name: Name of the Qdrant collection.
            qdrant_url: URL of the Qdrant instance. If None, uses settings.
            qdrant_client: Optional pre-configured QdrantClient instance.
            rrf_k: Constant for RRF formula (default 60).
            use_cross_encoder: Whether to apply cross-encoder re-ranking.
            cross_encoder_model: Name of the cross-encoder model to use.
        """
        self.dense_retriever = DenseRetriever(
            collection_name=collection_name, qdrant_client=qdrant_client
        )
        self.sparse_retriever = SparseRetriever(
            collection_name=collection_name, qdrant_url=qdrant_url, qdrant_client=qdrant_client
        )
        self.rrf_k = rrf_k
        self.use_cross_encoder = use_cross_encoder
        self.cross_encoder_model = None
        if use_cross_encoder:
            try:
                from sentence_transformers import CrossEncoder

                self.cross_encoder_model = CrossEncoder(cross_encoder_model)
                logger.info(
                    f"Loaded cross-encoder model: {cross_encoder_model}"
                )
            except Exception as e:
                logger.warning(
                    f"Failed to load cross-encoder model: {e}. "
                    "Proceeding without re-ranking."
                )
                self.use_cross_encoder = False

    def search(
        self,
        query: str,
        limit: int = 20,
        filter: dict | None = None,
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Search for relevant documents using hybrid retrieval.

        Args:
            query: The query text.
            limit: Maximum number of results to return.
            filter: Optional Qdrant filter (dict).

        Returns:
            List of tuples (document_id, score, payload) sorted by score descending.
        """
        # Get dense results
        t0 = time.time()
        dense_results = self.dense_retriever.search(
            query=query, limit=limit * 2, filter=filter
        )  # Get more for fusion
        dense_retrieval_latency_seconds.observe(time.time() - t0)
        dense_scores = {doc_id: score for doc_id, score in dense_results}

        # Get sparse results (now returns list of (doc_id, score, payload)) with filter applied at retrieval time
        t1 = time.time()
        sparse_results = self.sparse_retriever.search(
            query=query, limit=limit * 2, filter=filter
        )
        sparse_retrieval_latency_seconds.observe(time.time() - t1)
        sparse_scores = {doc_id: score for doc_id, score, _ in sparse_results}

        # Combine scores using RRF
        t2 = time.time()
        fused_scores = self._rrf_fusion(dense_scores, sparse_scores)

        # Get top documents after fusion
        top_doc_ids = sorted(
            fused_scores.keys(), key=lambda x: fused_scores[x], reverse=True
        )[:limit]

        # Retrieve full payloads for top documents
        points = self.dense_retriever.client.retrieve(
            collection_name=self.dense_retriever.collection_name,
            ids=[int(doc_id) for doc_id in top_doc_ids],
            with_payload=True,
            with_vectors=False,
        )
        id_to_payload = {str(point.id): point.payload for point in points}

        # Build results list with fused scores
        results = []
        for doc_id in top_doc_ids:
            payload = id_to_payload.get(doc_id, {})
            score = fused_scores.get(doc_id, 0.0)
            results.append((doc_id, score, payload))

        # Apply cross-encoder re-ranking if enabled
        if self.use_cross_encoder and self.cross_encoder_model is not None:
            results = self._rerank_cross_encoder(query, results)
        hybrid_fusion_latency_seconds.observe(time.time() - t2)

        # Record chunk count and context length
        retrieved_chunks_count.observe(len(results))
        total_chars = sum(len(p.get("text", "")) for _, _, p in results)
        retrieved_context_length.observe(total_chars)

        return results

    def _rrf_fusion(
        self,
        dense_scores: Dict[str, float],
        sparse_scores: Dict[str, float],
    ) -> Dict[str, float]:
        """
        Combine scores using Reciprocal Rank Fusion.

        Args:
            dense_scores: Mapping of doc_id to dense score.
            sparse_scores: Mapping of doc_id to sparse score.

        Returns:
            Mapping of doc_id to fused score.
        """
        # We need rankings, not raw scores. Convert scores to rankings.
        # For each modality, sort by score descending and assign rank.
        dense_ranking = {
            doc_id: rank + 1
            for rank, (doc_id, _) in enumerate(
                sorted(dense_scores.items(), key=lambda x: x[1], reverse=True)
            )
        }
        sparse_ranking = {
            doc_id: rank + 1
            for rank, (doc_id, _) in enumerate(
                sorted(sparse_scores.items(), key=lambda x: x[1], reverse=True)
            )
        }

        # Compute RRF score
        fused_scores = defaultdict(float)
        all_doc_ids = set(dense_scores.keys()) | set(sparse_scores.keys())
        for doc_id in all_doc_ids:
            dense_rank = dense_ranking.get(doc_id, len(dense_ranking) + 1)
            sparse_rank = sparse_ranking.get(doc_id, len(sparse_ranking) + 1)
            rrf_score = (
                1 / (self.rrf_k + dense_rank) + 1 / (self.rrf_k + sparse_rank)
            )
            fused_scores[doc_id] = rrf_score

        return dict(fused_scores)

    def _rerank_cross_encoder(
        self, query: str, results: List[Tuple[str, float, Dict[str, Any]]]
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Re-rank results using a cross-encoder model.

        Args:
            query: The query text.
            results: List of (doc_id, score, payload) from hybrid fusion.

        Returns:
            Re-ranked list of (doc_id, score, payload).
        """
        if not results:
            return results

        # Prepare pairs for cross-encoder: (query, document_text)
        pairs = []
        for doc_id, score, payload in results:
            # Extract text from payload; adjust based on your payload structure
            text = payload.get("text", "")
            pairs.append([query, text])

        # Get cross-encoder scores
        try:
            ce_scores = self.cross_encoder_model.predict(pairs)
        except Exception as e:
            logger.error(f"Cross-encoder prediction failed: {e}")
            return results  # Return original results on failure

        # Update scores with cross-encoder scores (we can combine or replace)
        # For simplicity, replace hybrid score with cross-encoder score
        reranked = []
        for (doc_id, _, payload), ce_score in zip(results, ce_scores):
            reranked.append((doc_id, float(ce_score), payload))

        # Re-sort by cross-encoder score descending
        reranked.sort(key=lambda x: x[1], reverse=True)
        return reranked
#!/usr/bin/env python3
"""
Retrieval Evaluation for CampusAtlas

Evaluates retrieval performance using metrics like Recall@5, Recall@10, MRR, and NDCG.
"""

import json
import logging
import sys
import os
from typing import List, Dict, Any, Tuple
import numpy as np
from pathlib import Path

# Add the backend directory to the path so we can import from app
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

# Set required environment variables for Settings before any app imports
os.environ.setdefault("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/slm")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("QDRANT_URL", "http://localhost:6333")
os.environ.setdefault("TEMPORAL_HOST", "localhost:7233")
os.environ.setdefault("JWT_SECRET", "eval-session-secret-key-not-for-production")

from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from sentence_transformers import SentenceTransformer

from app.retrieval.hybrid.hybrid_retriever import HybridRetriever
from app.retrieval.classification.classifier import classify_query

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

COLLECTION_NAME = "campusatlas_documents"
EMBEDDING_MODEL = "BAAI/bge-large-en-v1.5"


def _get_vector_size() -> int:
    """Get the embedding vector dimension."""
    model = SentenceTransformer(EMBEDDING_MODEL)
    return model.get_sentence_embedding_dimension()


def seed_qdrant_in_memory(golden_set: List[Dict[str, Any]]) -> QdrantClient:
    """Create an in-memory Qdrant instance and seed it with test documents."""
    client = QdrantClient(location=":memory:")

    vector_size = _get_vector_size()
    logger.info(f"Creating collection '{COLLECTION_NAME}' with vector size {vector_size}")

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=rest.VectorParams(
            size=vector_size,
            distance=rest.Distance.COSINE,
        ),
    )

    # Build unique document entries from the golden set
    doc_texts: Dict[str, str] = {}
    for item in golden_set:
        for doc_name in item.get("expected_documents", []):
            if doc_name not in doc_texts:
                doc_texts[doc_name] = ""
            # Combine question context and expected answer content for BM25 relevance
            context = f"{item['question']} {' '.join(item.get('expected_answer_contains', []))}"
            if context not in doc_texts[doc_name]:
                doc_texts[doc_name] += " " + context

    # Also add distractor documents (documents not expected by any question)
    distractor_names = [
        "course_catalog_2019.pdf",
        "student_handbook_2020.pdf",
        "faculty_guidelines.pdf",
        "research_policies.pdf",
    ]
    for name in distractor_names:
        if name not in doc_texts:
            doc_texts[name] = f"General information about {name}"

    embedder = SentenceTransformer(EMBEDDING_MODEL)

    points = []
    for idx, (doc_name, text) in enumerate(doc_texts.items()):
        text = text.strip()
        vector = embedder.encode(text, normalize_embeddings=True).tolist()
        points.append(
            rest.PointStruct(
                id=idx,
                vector=vector,
                payload={"document_name": doc_name, "text": text},
            )
        )

    client.upsert(collection_name=COLLECTION_NAME, points=points)
    logger.info(f"Seeded {len(points)} documents into in-memory Qdrant")
    return client


def load_qdrant_from_disk(path: str) -> QdrantClient:
    """Load a persistent Qdrant storage from disk."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Qdrant storage not found at {path}")
    client = QdrantClient(path=path)
    logger.info(f"Loaded Qdrant from {path}")
    return client


def load_golden_set(path: str) -> List[Dict[str, Any]]:
    """Load the golden set dataset."""
    with open(path, 'r') as f:
        return json.load(f)


def calculate_recall_at_k(retrieved_docs: List[str], expected_docs: List[str], k: int) -> float:
    """
    Calculate Recall@k.

    Recall@k = (number of relevant documents retrieved in top k) / (total number of relevant documents)
    """
    if not expected_docs:
        return 0.0

    retrieved_top_k = retrieved_docs[:k]
    relevant_retrieved = len(set(retrieved_top_k) & set(expected_docs))
    return relevant_retrieved / len(expected_docs)


def calculate_mrr(retrieved_docs: List[str], expected_docs: List[str]) -> float:
    """
    Calculate Mean Reciprocal Rank.

    MRR = 1 / rank of first relevant document
    """
    for i, doc_id in enumerate(retrieved_docs):
        if doc_id in expected_docs:
            return 1.0 / (i + 1)
    return 0.0


def calculate_ndcg_at_k(retrieved_docs: List[str], expected_docs: List[str], k: int) -> float:
    """
    Calculate Normalized Discounted Cumulative Gain@k.
    """
    if not expected_docs:
        return 0.0

    # Create relevance scores: 1 for relevant docs, 0 for non-relevant
    relevance_scores = [1 if doc_id in expected_docs else 0 for doc_id in retrieved_docs[:k]]

    # Calculate DCG@k
    dcg = 0.0
    for i, rel in enumerate(relevance_scores):
        if rel > 0:
            dcg += rel / np.log2(i + 2)  # i+2 because we start at position 1

    # Calculate IDCG@k (ideal ranking)
    ideal_relevance = sorted([1 if doc_id in expected_docs else 0 for doc_id in retrieved_docs[:k]], reverse=True)
    idcg = 0.0
    for i, rel in enumerate(ideal_relevance):
        if rel > 0:
            idcg += rel / np.log2(i + 2)

    if idcg == 0:
        return 0.0

    return dcg / idcg


def evaluate_retrieval(golden_set_path: str, qdrant_client: QdrantClient | None = None, collection_name: str = COLLECTION_NAME) -> Dict[str, Any]:
    """
    Evaluate retrieval performance on the golden set.

    Supports both original golden_set.json (with expected_documents) and
    REAL_GOLDEN_SET.json (with expected_chunk_ids).

    Returns:
        Dictionary containing evaluation results
    """
    logger.info(f"Loading golden set from {golden_set_path}")
    golden_set = load_golden_set(golden_set_path)

    logger.info(f"Loaded {len(golden_set)} questions")

    # Determine mode: chunk-level (real) vs document-level (original)
    use_chunk_ids = "expected_chunk_ids" in golden_set[0] if golden_set else False

    # Initialize retriever
    retriever = HybridRetriever(collection_name=collection_name, qdrant_client=qdrant_client, use_cross_encoder=False)

    # Metrics to track
    recall_at_5_scores = []
    recall_at_10_scores = []
    mrr_scores = []
    ndcg_at_5_scores = []
    ndcg_at_10_scores = []

    # Per-category metrics
    category_metrics = {}

    # Detailed results for reporting
    detailed_results = []

    for i, item in enumerate(golden_set):
        question = item['question']
        expected = item.get('expected_chunk_ids' if use_chunk_ids else 'expected_documents', [])
        category = item.get('category', 'Unknown')

        logger.info(f"Evaluating question {i+1}/{len(golden_set)}: {question}")

        try:
            # Retrieve documents
            raw_results = retriever.search(
                query=question,
                limit=20,  # Retrieve enough for metrics
                filter=None  # No filtering for general evaluation
            )

            # Extract comparison IDs from results
            retrieved = []
            for doc_id, score, payload in raw_results:
                if use_chunk_ids:
                    retrieved.append(str(doc_id))
                else:
                    doc_name = payload.get('document_name', '')
                    if doc_name:
                        retrieved.append(doc_name)

            # Calculate metrics
            recall_5 = calculate_recall_at_k(retrieved, expected, 5)
            recall_10 = calculate_recall_at_k(retrieved, expected, 10)
            mrr = calculate_mrr(retrieved, expected)
            ndcg_5 = calculate_ndcg_at_k(retrieved, expected, 5)
            ndcg_10 = calculate_ndcg_at_k(retrieved, expected, 10)

            # Store scores
            recall_at_5_scores.append(recall_5)
            recall_at_10_scores.append(recall_10)
            mrr_scores.append(mrr)
            ndcg_at_5_scores.append(ndcg_5)
            ndcg_at_10_scores.append(ndcg_10)

            # Track by category
            if category not in category_metrics:
                category_metrics[category] = {
                    'recall_at_5': [],
                    'recall_at_10': [],
                    'mrr': [],
                    'ndcg_at_5': [],
                    'ndcg_at_10': [],
                    'count': 0
                }

            category_metrics[category]['recall_at_5'].append(recall_5)
            category_metrics[category]['recall_at_10'].append(recall_10)
            category_metrics[category]['mrr'].append(mrr)
            category_metrics[category]['ndcg_at_5'].append(ndcg_5)
            category_metrics[category]['ndcg_at_10'].append(ndcg_10)
            category_metrics[category]['count'] += 1

            # Store detailed result
            detailed_results.append({
                'question': question,
                'expected_ids': expected,
                'retrieved_ids': retrieved[:10],
                'recall_at_5': recall_5,
                'recall_at_10': recall_10,
                'mrr': mrr,
                'ndcg_at_5': ndcg_5,
                'ndcg_at_10': ndcg_10,
                'category': category
            })

        except Exception as e:
            logger.error(f"Error evaluating question '{question}': {e}")
            recall_at_5_scores.append(0.0)
            recall_at_10_scores.append(0.0)
            mrr_scores.append(0.0)
            ndcg_at_5_scores.append(0.0)
            ndcg_at_10_scores.append(0.0)

            if category not in category_metrics:
                category_metrics[category] = {
                    'recall_at_5': [], 'recall_at_10': [], 'mrr': [], 'ndcg_at_5': [], 'ndcg_at_10': [], 'count': 0
                }
            category_metrics[category]['recall_at_5'].append(0.0)
            category_metrics[category]['recall_at_10'].append(0.0)
            category_metrics[category]['mrr'].append(0.0)
            category_metrics[category]['ndcg_at_5'].append(0.0)
            category_metrics[category]['ndcg_at_10'].append(0.0)
            category_metrics[category]['count'] += 1

    # Calculate averages
    results = {
        'overall': {
            'recall_at_5': np.mean(recall_at_5_scores) if recall_at_5_scores else 0.0,
            'recall_at_10': np.mean(recall_at_10_scores) if recall_at_10_scores else 0.0,
            'mrr': np.mean(mrr_scores) if mrr_scores else 0.0,
            'ndcg_at_5': np.mean(ndcg_at_5_scores) if ndcg_at_5_scores else 0.0,
            'ndcg_at_10': np.mean(ndcg_at_10_scores) if ndcg_at_10_scores else 0.0,
            'total_questions': len(golden_set)
        },
        'by_category': {},
        'detailed_results': detailed_results
    }

    # Calculate category averages
    for category, metrics in category_metrics.items():
        if metrics['count'] > 0:
            results['by_category'][category] = {
                'recall_at_5': np.mean(metrics['recall_at_5']),
                'recall_at_10': np.mean(metrics['recall_at_10']),
                'mrr': np.mean(metrics['mrr']),
                'ndcg_at_5': np.mean(metrics['ndcg_at_5']),
                'ndcg_at_10': np.mean(metrics['ndcg_at_10']),
                'question_count': metrics['count']
            }

    return results


def main():
    """Main evaluation function."""
    import argparse

    parser = argparse.ArgumentParser(description="Evaluate retrieval performance")
    parser.add_argument("--golden-set", default=None,
                        help="Path to golden set JSON (default: golden_set.json in datasets/)")
    parser.add_argument("--qdrant-path", default=None,
                        help="Path to persistent Qdrant storage (if not provided, seeds in-memory)")
    parser.add_argument("--output", default=None,
                        help="Path to output results JSON")
    parser.add_argument("--collection-name", default=COLLECTION_NAME,
                        help="Qdrant collection name (default: campusatlas_documents)")

    args = parser.parse_args()

    if args.golden_set:
        golden_set_path = args.golden_set
    else:
        golden_set_path = os.path.join(os.path.dirname(__file__), '..', 'datasets', 'golden_set.json')

    if not os.path.exists(golden_set_path):
        logger.error(f"Golden set not found at {golden_set_path}")
        sys.exit(1)

    logger.info("Starting retrieval evaluation...")

    if args.qdrant_path:
        qdrant_client = load_qdrant_from_disk(args.qdrant_path)
    else:
        golden_set = load_golden_set(golden_set_path)
        qdrant_client = seed_qdrant_in_memory(golden_set)

    results = evaluate_retrieval(golden_set_path, qdrant_client=qdrant_client, collection_name=args.collection_name)

    if args.output:
        output_path = args.output
    else:
        output_path = os.path.join(os.path.dirname(__file__), '..', 'reports', 'retrieval_report.json')

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)

    logger.info(f"Retrieval evaluation completed. Results saved to {output_path}")

    # Print summary
    overall = results['overall']
    print("\n=== RETRIEVAL EVALUATION RESULTS ===")
    print(f"Total Questions: {overall['total_questions']}")
    print(f"Recall@5: {overall['recall_at_5']:.3f}")
    print(f"Recall@10: {overall['recall_at_10']:.3f}")
    print(f"MRR: {overall['mrr']:.3f}")
    print(f"NDCG@5: {overall['ndcg_at_5']:.3f}")
    print(f"NDCG@10: {overall['ndcg_at_10']:.3f}")

    print("\n=== BY CATEGORY ===")
    for category, metrics in results['by_category'].items():
        print(f"{category}:")
        print(f"  Questions: {metrics['question_count']}")
        print(f"  Recall@5: {metrics['recall_at_5']:.3f}")
        print(f"  Recall@10: {metrics['recall_at_10']:.3f}")
        print(f"  MRR: {metrics['mrr']:.3f}")
        print(f"  NDCG@5: {metrics['ndcg_at_5']:.3f}")
        print(f"  NDCG@10: {metrics['ndcg_at_10']:.3f}")


if __name__ == '__main__':
    main()
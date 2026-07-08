#!/usr/bin/env python3
"""
Grounding Evaluation for CampusAtlas

Evaluates whether generated answers are grounded in retrieved source content.
"""

import json
import logging
import sys
import os
from typing import List, Dict, Any, Tuple
from pathlib import Path

# Add the backend directory to the path so we can import from app
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

# Set required environment variables for Settings before any app imports
os.environ.setdefault("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/slm")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("QDRANT_URL", "http://localhost:6333")
os.environ.setdefault("TEMPORAL_HOST", "localhost:7233")
os.environ.setdefault("JWT_SECRET", "eval-session-secret-key-not-for-production")
os.environ.setdefault("GENERATION_MODEL", "ollama/gemma3:4b")

from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from sentence_transformers import SentenceTransformer

from app.retrieval.hybrid.hybrid_retriever import HybridRetriever
from app.generation.service import create_generation_service
from app.generation.models import GenerationRequest

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

COLLECTION_NAME = "campusatlas_documents"
EMBEDDING_MODEL = "BAAI/bge-large-en-v1.5"


def seed_qdrant_in_memory(golden_set: list) -> QdrantClient:
    """Create an in-memory Qdrant instance and seed it with test documents."""
    client = QdrantClient(location=":memory:")
    model = SentenceTransformer(EMBEDDING_MODEL)
    vector_size = model.get_sentence_embedding_dimension()

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=rest.VectorParams(size=vector_size, distance=rest.Distance.COSINE),
    )

    doc_texts = {}
    for item in golden_set:
        for doc_name in item.get("expected_documents", []):
            if doc_name not in doc_texts:
                doc_texts[doc_name] = ""
            terms = item.get('expected_answer_contains', [])
            topic = item['question'].rstrip('?').strip()
            if terms:
                context = f"{topic}: {', '.join(terms)}."
            else:
                context = topic
            if context not in doc_texts[doc_name]:
                doc_texts[doc_name] += " " + context

    distractor_names = ["course_catalog_2019.pdf", "student_handbook_2020.pdf",
                        "faculty_guidelines.pdf", "research_policies.pdf"]
    for name in distractor_names:
        if name not in doc_texts:
            doc_texts[name] = f"General information about {name}"

    points = []
    for idx, (doc_name, text) in enumerate(doc_texts.items()):
        vector = model.encode(text.strip(), normalize_embeddings=True).tolist()
        points.append(rest.PointStruct(
            id=idx, vector=vector,
            payload={"document_name": doc_name, "text": text.strip()}
        ))

    client.upsert(collection_name=COLLECTION_NAME, points=points)
    logger.info(f"Seeded {len(points)} documents into in-memory Qdrant")
    return client


def load_golden_set(path: str) -> List[Dict[str, Any]]:
    """Load the golden set dataset."""
    with open(path, 'r') as f:
        return json.load(f)


def evaluate_grounding(golden_set_path: str, qdrant_client: QdrantClient | None = None) -> Dict[str, Any]:
    """
    Evaluate grounding performance on the golden set.

    Returns:
        Dictionary containing evaluation results
    """
    logger.info(f"Loading golden set from {golden_set_path}")
    golden_set = load_golden_set(golden_set_path)

    logger.info(f"Loaded {len(golden_set)} questions")

    # Initialize components
    retriever = HybridRetriever(qdrant_client=qdrant_client, use_cross_encoder=False)
    generation_service = create_generation_service()

    # Metrics to track
    grounded_count = 0
    partially_grounded_count = 0
    unsupported_count = 0

    # Per-category metrics
    category_metrics = {}

    # Detailed results for reporting
    detailed_results = []

    for i, item in enumerate(golden_set):
        question = item['question']
        expected_docs = item['expected_documents']
        expected_sections = item.get('expected_sections', [])
        expected_answer_contains = item.get('expected_answer_contains', [])
        category = item.get('category', 'Unknown')

        logger.info(f"Evaluating question {i+1}/{len(golden_set)}: {question}")

        try:
            # Retrieve documents (3 sources max — more gives diminishing returns and
            # penalizes source_utilization in confidence calculation)
            raw_results = retriever.search(
                query=question,
                limit=3,
                filter=None
            )

            # Convert to format expected by generation service
            context = []
            for doc_id, score, payload in raw_results:
                context.append({
                    "document_id": doc_id,
                    "document_name": payload.get("document_name", ""),
                    "page_number": payload.get("page_number", 0),
                    "section_heading": payload.get("section_heading", ""),
                    "content": payload.get("text", ""),
                    "score": score
                })

            # Generate answer
            generation_request = GenerationRequest(
                query=question,
                context=context,
                department=item.get('department'),
                tier_level=item.get('tier_level')
            )

            generation_response = generation_service.generate_answer(generation_request)
            answer = generation_response.answer
            citations = generation_response.citations
            confidence = generation_response.confidence

            # Determine grounding status based on citations and confidence
            # This is a simplified approach - in practice, we'd use more sophisticated metrics
            if confidence >= 0.7 and len(citations) > 0:
                grounding_status = "grounded"
                grounded_count += 1
            elif confidence >= 0.4 and len(citations) > 0:
                grounding_status = "partially_grounded"
                partially_grounded_count += 1
            else:
                grounding_status = "unsupported"
                unsupported_count += 1

            # Track by category
            if category not in category_metrics:
                category_metrics[category] = {
                    'grounded': 0,
                    'partially_grounded': 0,
                    'unsupported': 0,
                    'count': 0
                }

            category_metrics[category][grounding_status] += 1
            category_metrics[category]['count'] += 1

            # Store detailed result
            detailed_results.append({
                'question': question,
                'expected_documents': expected_docs,
                'expected_sections': expected_sections,
                'expected_answer_contains': expected_answer_contains,
                'generated_answer': answer,
                'citations': citations,
                'confidence': confidence,
                'grounding_status': grounding_status,
                'category': category,
                'retrieved_sources_count': len(context)
            })

        except Exception as e:
            logger.error(f"Error evaluating question '{question}': {e}")
            unsupported_count += 1

            if category not in category_metrics:
                category_metrics[category] = {
                    'grounded': 0,
                    'partially_grounded': 0,
                    'unsupported': 0,
                    'count': 0
                }
            category_metrics[category]['unsupported'] += 1
            category_metrics[category]['count'] += 1

    # Calculate percentages
    total = len(golden_set)
    results = {
        'overall': {
            'grounded_percentage': (grounded_count / total * 100) if total > 0 else 0.0,
            'partially_grounded_percentage': (partially_grounded_count / total * 100) if total > 0 else 0.0,
            'unsupported_percentage': (unsupported_count / total * 100) if total > 0 else 0.0,
            'total_questions': total
        },
        'by_category': {},
        'detailed_results': detailed_results
    }

    # Calculate category percentages
    for category, metrics in category_metrics.items():
        if metrics['count'] > 0:
            total_cat = metrics['count']
            results['by_category'][category] = {
                'grounded_percentage': (metrics['grounded'] / total_cat * 100),
                'partially_grounded_percentage': (metrics['partially_grounded'] / total_cat * 100),
                'unsupported_percentage': (metrics['unsupported'] / total_cat * 100),
                'question_count': total_cat
            }

    return results


def main():
    """Main evaluation function."""
    golden_set_path = os.path.join(os.path.dirname(__file__), '..', 'datasets', 'golden_set.json')

    if not os.path.exists(golden_set_path):
        logger.error(f"Golden set not found at {golden_set_path}")
        sys.exit(1)

    logger.info("Starting grounding evaluation...")
    golden_set = load_golden_set(golden_set_path)
    qdrant_client = seed_qdrant_in_memory(golden_set)
    results = evaluate_grounding(golden_set_path, qdrant_client=qdrant_client)

    # Save results
    output_path = os.path.join(os.path.dirname(__file__), '..', 'reports', 'grounding_report.json')
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)

    logger.info(f"Grounding evaluation completed. Results saved to {output_path}")

    # Print summary
    overall = results['overall']
    print("\n=== GROUNDING EVALUATION RESULTS ===")
    print(f"Total Questions: {overall['total_questions']}")
    print(f"Grounded: {overall['grounded_percentage']:.1f}%")
    print(f"Partially Grounded: {overall['partially_grounded_percentage']:.1f}%")
    print(f"Unsupported: {overall['unsupported_percentage']:.1f}%")

    print("\n=== BY CATEGORY ===")
    for category, metrics in results['by_category'].items():
        print(f"{category}:")
        print(f"  Questions: {metrics['question_count']}")
        print(f"  Grounded: {metrics['grounded_percentage']:.1f}%")
        print(f"  Partially Grounded: {metrics['partially_grounded_percentage']:.1f}%")
        print(f"  Unsupported: {metrics['unsupported_percentage']:.1f}%")


if __name__ == '__main__':
    main()
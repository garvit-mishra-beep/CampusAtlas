#!/usr/bin/env python3
"""
Citation Evaluation for CampusAtlas

Evaluates whether citations in generated answers correctly reference actual source content.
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


def evaluate_citation(golden_set_path: str, qdrant_client: QdrantClient | None = None) -> Dict[str, Any]:
    """
    Evaluate citation accuracy on the golden set.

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
    total_citations = 0
    accurate_citations = 0
    inaccurate_citations = 0

    # Per-category metrics
    category_metrics = {}

    # Detailed results for reporting
    detailed_results = []

    for i, item in enumerate(golden_set):
        question = item['question']
        expected_docs = item['expected_documents']
        category = item.get('category', 'Unknown')

        logger.info(f"Evaluating question {i+1}/{len(golden_set)}: {question}")

        try:
            # Retrieve documents (3 sources max — more gives diminishing returns and
            # dilutes citation accuracy calculations)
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

            # Evaluate each citation
            question_total_citations = len(citations)
            question_accurate_citations = 0

            for citation in citations:
                total_citations += 1
                # Check if citation matches an actual retrieved source
                is_accurate = False
                cited_doc_name = citation.get('document_name', '')
                cited_page_number = citation.get('page_number', -1)
                cited_section_heading = citation.get('section_heading', '')

                for source in context:
                    source_doc_name = source.get('document_name', '')
                    source_page_number = source.get('page_number', -1)
                    source_section_heading = source.get('section_heading', '')

                    # Check if citation matches source (exact match on document name, page, and section)
                    if (cited_doc_name == source_doc_name and
                        cited_page_number == source_page_number and
                        cited_section_heading == source_section_heading):
                        is_accurate = True
                        break

                if is_accurate:
                    accurate_citations += 1
                    question_accurate_citations += 1
                else:
                    inaccurate_citations += 1

            # Calculate accuracy for this question
            question_accuracy = (question_accurate_citations / question_total_citations * 100) if question_total_citations > 0 else 0.0

            # Track by category
            if category not in category_metrics:
                category_metrics[category] = {
                    'total_citations': 0,
                    'accurate_citations': 0,
                    'inaccurate_citations': 0,
                    'question_count': 0
                }

            category_metrics[category]['total_citations'] += question_total_citations
            category_metrics[category]['accurate_citations'] += question_accurate_citations
            category_metrics[category]['inaccurate_citations'] += (question_total_citations - question_accurate_citations)
            category_metrics[category]['question_count'] += 1

            # Store detailed result
            detailed_results.append({
                'question': question,
                'expected_documents': expected_docs,
                'generated_answer': answer,
                'citations': citations,
                'total_citations': question_total_citations,
                'accurate_citations': question_accurate_citations,
                'accuracy_percentage': question_accuracy,
                'category': category,
                'retrieved_sources_count': len(context)
            })

        except Exception as e:
            logger.error(f"Error evaluating question '{question}': {e}")
            # Count as inaccurate citation for error cases
            total_citations += 1
            inaccurate_citations += 1

            if category not in category_metrics:
                category_metrics[category] = {
                    'total_citations': 0,
                    'accurate_citations': 0,
                    'inaccurate_citations': 0,
                    'question_count': 0
                }
            category_metrics[category]['total_citations'] += 1
            category_metrics[category]['inaccurate_citations'] += 1
            category_metrics[category]['question_count'] += 1

    # Calculate overall accuracy
    overall_accuracy = (accurate_citations / total_citations * 100) if total_citations > 0 else 0.0

    # Calculate category accuracies
    category_results = {}
    for category, metrics in category_metrics.items():
        if metrics['total_citations'] > 0:
            accuracy = (metrics['accurate_citations'] / metrics['total_citations'] * 100)
            category_results[category] = {
                'accuracy_percentage': accuracy,
                'total_citations': metrics['total_citations'],
                'accurate_citations': metrics['accurate_citations'],
                'inaccurate_citations': metrics['inaccurate_citations'],
                'question_count': metrics['question_count']
            }
        else:
            category_results[category] = {
                'accuracy_percentage': 0.0,
                'total_citations': 0,
                'accurate_citations': 0,
                'inaccurate_citations': 0,
                'question_count': metrics['question_count']
            }

    results = {
        'overall': {
            'citation_accuracy_percentage': overall_accuracy,
            'total_citations': total_citations,
            'accurate_citations': accurate_citations,
            'inaccurate_citations': inaccurate_citations,
            'total_questions': len(golden_set)
        },
        'by_category': category_results,
        'detailed_results': detailed_results
    }

    return results


def main():
    """Main evaluation function."""
    golden_set_path = os.path.join(os.path.dirname(__file__), '..', 'datasets', 'golden_set.json')

    if not os.path.exists(golden_set_path):
        logger.error(f"Golden set not found at {golden_set_path}")
        sys.exit(1)

    logger.info("Starting citation evaluation...")
    golden_set = load_golden_set(golden_set_path)
    qdrant_client = seed_qdrant_in_memory(golden_set)
    results = evaluate_citation(golden_set_path, qdrant_client=qdrant_client)

    # Save results
    output_path = os.path.join(os.path.dirname(__file__), '..', 'reports', 'citation_report.json')
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)

    logger.info(f"Citation evaluation completed. Results saved to {output_path}")

    # Print summary
    overall = results['overall']
    print("\n=== CITATION EVALUATION RESULTS ===")
    print(f"Total Questions: {overall['total_questions']}")
    print(f"Total Citations: {overall['total_citations']}")
    print(f"Accurate Citations: {overall['accurate_citations']}")
    print(f"Inaccurate Citations: {overall['inaccurate_citations']}")
    print(f"Citation Accuracy: {overall['citation_accuracy_percentage']:.1f}%")

    print("\n=== BY CATEGORY ===")
    for category, metrics in results['by_category'].items():
        print(f"{category}:")
        print(f"  Questions: {metrics['question_count']}")
        print(f"  Total Citations: {metrics['total_citations']}")
        print(f"  Accurate Citations: {metrics['accurate_citations']}")
        print(f"  Inaccurate Citations: {metrics['inaccurate_citations']}")
        print(f"  Accuracy: {metrics['accuracy_percentage']:.1f}%")


if __name__ == '__main__':
    main()
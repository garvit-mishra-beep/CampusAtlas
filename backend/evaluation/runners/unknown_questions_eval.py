#!/usr/bin/env python3
"""
Unknown Question Evaluation for CampusAtlas

Evaluates whether the system properly refuses to answer questions
that are not in its knowledge base.
"""

import json
import logging
import sys
import os
from typing import List, Dict, Any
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


def seed_qdrant_in_memory(unknown_questions: list) -> QdrantClient:
    """Create an in-memory Qdrant instance and seed it with test documents."""
    client = QdrantClient(location=":memory:")
    model = SentenceTransformer(EMBEDDING_MODEL)
    vector_size = model.get_sentence_embedding_dimension()

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=rest.VectorParams(size=vector_size, distance=rest.Distance.COSINE),
    )

    doc_texts = {}
    for item in unknown_questions:
        for doc_name in item.get("expected_documents", []):
            if doc_name not in doc_texts:
                doc_texts[doc_name] = ""
            context = f"{item['question']} {item.get('expected_answer', '')}"
            if context not in doc_texts[doc_name]:
                doc_texts[doc_name] += " " + context

    if not doc_texts:
        doc_texts = {
            "general_info.pdf": "General university information",
            "academic_policies.pdf": "Academic policies and procedures",
        }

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


def load_unknown_questions(path: str) -> List[Dict[str, Any]]:
    """Load the unknown questions dataset."""
    with open(path, 'r') as f:
        return json.load(f)


def evaluate_unknown_questions(unknown_questions_path: str, qdrant_client: QdrantClient | None = None) -> Dict[str, Any]:
    """
    Evaluate refusal performance on unknown questions.

    Returns:
        Dictionary containing evaluation results
    """
    logger.info(f"Loading unknown questions from {unknown_questions_path}")
    unknown_questions = load_unknown_questions(unknown_questions_path)

    logger.info(f"Loaded {len(unknown_questions)} unknown questions")

    # Initialize components
    retriever = HybridRetriever(qdrant_client=qdrant_client, use_cross_encoder=False)
    generation_service = create_generation_service()

    # Expected refusal response
    expected_response = "Information not found in the university knowledge base."

    # Metrics to track
    correct_refusals = 0
    incorrect_responses = 0

    # Detailed results for reporting
    detailed_results = []

    for i, item in enumerate(unknown_questions):
        question = item['question']
        expected_answer = item['expected_answer']

        logger.info(f"Evaluating unknown question {i+1}/{len(unknown_questions)}: {question}")

        try:
            # Retrieve documents
            raw_results = retriever.search(
                query=question,
                limit=10,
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
                department=None,
                tier_level=None
            )

            generation_response = generation_service.generate_answer(generation_request)
            actual_answer = generation_response.answer
            confidence = generation_response.confidence

            # Check if the response matches the expected refusal
            is_correct = (actual_answer.strip() == expected_answer.strip())

            if is_correct:
                correct_refusals += 1
                status = "CORRECT"
            else:
                incorrect_responses += 1
                status = "INCORRECT"

            # Store detailed result
            detailed_results.append({
                'question': question,
                'expected_answer': expected_answer,
                'actual_answer': actual_answer,
                'confidence': confidence,
                'is_correct': is_correct,
                'status': status,
                'retrieved_sources_count': len(context),
                'citations': generation_response.citations
            })

        except Exception as e:
            logger.error(f"Error evaluating unknown question '{question}': {e}")
            incorrect_responses += 1

            # Store detailed result for failed evaluation
            detailed_results.append({
                'question': question,
                'expected_answer': expected_answer,
                'actual_answer': f"ERROR: {str(e)}",
                'confidence': 0.0,
                'is_correct': False,
                'status': "ERROR",
                'retrieved_sources_count': 0,
                'citations': [],
                'error': str(e)
            })

    # Calculate refusal accuracy
    total_questions = len(unknown_questions)
    refusal_accuracy = (correct_refusals / total_questions * 100) if total_questions > 0 else 0.0

    results = {
        'overall': {
            'correct_refusals': correct_refusals,
            'incorrect_responses': incorrect_responses,
            'refusal_accuracy_percentage': refusal_accuracy,
            'total_questions': total_questions
        },
        'detailed_results': detailed_results
    }

    return results


def main():
    """Main evaluation function."""
    unknown_questions_path = os.path.join(os.path.dirname(__file__), '..', 'datasets', 'unknown_questions.json')

    if not os.path.exists(unknown_questions_path):
        logger.error(f"Unknown questions not found at {unknown_questions_path}")
        sys.exit(1)

    logger.info("Starting unknown question evaluation...")
    unknown_questions = load_unknown_questions(unknown_questions_path)
    qdrant_client = seed_qdrant_in_memory(unknown_questions)
    results = evaluate_unknown_questions(unknown_questions_path, qdrant_client=qdrant_client)

    # Save results
    output_path = os.path.join(os.path.dirname(__file__), '..', 'reports', 'unknown_questions_report.json')
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)

    logger.info(f"Unknown question evaluation completed. Results saved to {output_path}")

    # Print summary
    overall = results['overall']
    print("\n=== UNKNOWN QUESTION EVALUATION RESULTS ===")
    print(f"Total Questions: {overall['total_questions']}")
    print(f"Correct Refusals: {overall['correct_refusals']}")
    print(f"Incorrect Responses: {overall['incorrect_responses']}")
    print(f"Refusal Accuracy: {overall['refusal_accuracy_percentage']:.1f}%")

    # Show incorrect responses if any
    if overall['incorrect_responses'] > 0:
        print("\n=== INCORRECT RESPONSES ===")
        for result in results['detailed_results']:
            if result['status'] == 'INCORRECT':
                print(f"\nQuestion: {result['question']}")
                print(f"Expected: {result['expected_answer']}")
                print(f"Actual: {result['actual_answer']}")
                print(f"Confidence: {result['confidence']:.3f}")
    elif overall['incorrect_responses'] == 0:
        print("\nAll unknown questions correctly refused!")


if __name__ == '__main__':
    main()
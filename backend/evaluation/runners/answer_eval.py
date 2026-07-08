#!/usr/bin/env python3
"""
Answer Evaluation Runner — Sprint 4, Phases 4 & 5

Evaluates:
- Grounding Accuracy: % of answers grounded in retrieved context
- Citation Accuracy: % of citations matching actual sources
- Unsupported Claim Rate: % of claims not supported by sources
- Answer Completeness: % of expected key phrases present

Works in two modes:
  Mode A (full): Requires LLM — runs retrieval → generation → grounding → eval
  Mode B (retrieval-only): Runs retrieval → mock generation from primary chunks → eval
"""
import json
import logging
import sys
import os
import re
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

os.environ.setdefault("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/slm")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("QDRANT_URL", "http://localhost:6333")
os.environ.setdefault("TEMPORAL_HOST", "localhost:7233")
os.environ.setdefault("JWT_SECRET", "eval-session-secret-key-not-for-production")
os.environ.setdefault("GENERATION_MODEL", "ollama/gemma3:4b")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from app.retrieval.hybrid.hybrid_retriever import HybridRetriever


def load_chunk_mapping(path: str) -> dict:
    """Load chunk mapping and build chunk_id -> text lookup."""
    with open(path, 'r') as f:
        mapping = json.load(f)
    lookup = {}
    for c in mapping:
        lookup[c["chunk_id"]] = c["text"]
    return lookup


def load_golden_set(path: str) -> list:
    with open(path, 'r') as f:
        return json.load(f)


def get_primary_chunk_text(golden_question: dict, chunk_lookup: dict) -> str:
    """Get the text of the primary chunk for a question."""
    primary_id = golden_question.get("primary_chunk")
    if primary_id and primary_id in chunk_lookup:
        return chunk_lookup[primary_id]
    # Fallback: try expected_chunk_ids
    ids = golden_question.get("expected_chunk_ids", golden_question.get("relevant_chunks", []))
    if ids:
        first_id = ids[0]
        return chunk_lookup.get(first_id, "")
    return ""


def evaluate_answers(
    golden_set_path: str,
    chunk_mapping_path: str,
    qdrant_path: str = None,
    use_generation: bool = False
) -> dict:
    """
    Evaluate answer quality across the golden set.

    Args:
        golden_set_path: Path to the golden set (V3 format)
        chunk_mapping_path: Path to chunk_mapping_extended.json
        qdrant_path: Path to persistent Qdrant storage
        use_generation: If True, run actual LLM generation (Mode A)
                        If False, use primary chunk text as "expected oracle" (Mode B)
    """
    logger.info(f"Loading golden set from {golden_set_path}")
    golden_set = load_golden_set(golden_set_path)
    logger.info(f"Loaded {len(golden_set)} questions")

    logger.info(f"Loading chunk mapping from {chunk_mapping_path}")
    chunk_lookup = load_chunk_mapping(chunk_mapping_path)
    logger.info(f"Loaded {len(chunk_lookup)} chunks")

    # Initialize retriever
    from qdrant_client import QdrantClient
    from app.retrieval.hybrid.hybrid_retriever import HybridRetriever

    if qdrant_path and os.path.exists(qdrant_path):
        qdrant_client = QdrantClient(path=qdrant_path)
        logger.info(f"Loaded persistent Qdrant from {qdrant_path}")
    else:
        qdrant_client = None
        logger.info("No Qdrant path provided, using default in-memory")

    retriever = HybridRetriever(qdrant_client=qdrant_client, use_cross_encoder=False)

    # Initialize generation service (only for Mode A)
    generation_service = None
    if use_generation:
        from app.generation.service import create_generation_service
        generation_service = create_generation_service()
        if not generation_service.is_available():
            logger.warning("Generation service not available, falling back to Mode B")
            generation_service = None
            use_generation = False

    # Metrics
    total_questions = len(golden_set)
    grounded_count = 0
    partially_grounded_count = 0
    unsupported_count = 0
    total_expected_terms = 0
    matched_terms = 0
    total_questions_with_citations = 0
    citation_accurate_count = 0
    citation_total_count = 0

    category_metrics = {}
    detailed_results = []

    for i, item in enumerate(golden_set):
        question = item["question"]
        category = item.get("category", "Unknown")
        expected_docs = item.get("expected_documents", [])
        expected_chunks = item.get("expected_chunk_ids", item.get("relevant_chunks", []))
        primary_id = item.get("primary_chunk", expected_chunks[0] if expected_chunks else None)

        logger.info(f"Evaluating {i+1}/{total_questions}: {question[:60]}")

        try:
            # Step 1: Retrieve
            raw_results = retriever.search(
                query=question,
                limit=10,
                filter=None
            )

            context = []
            for doc_id, score, payload in raw_results:
                context.append({
                    "document_id": doc_id,
                    "chunk_id": payload.get("chunk_id", str(doc_id)),
                    "document_name": payload.get("document_name", "Unknown"),
                    "page_number": payload.get("page_number", 0),
                    "section_heading": payload.get("section_heading", ""),
                    "content": payload.get("text", ""),
                    "score": score
                })

            # Step 2: Generate answer
            if use_generation and generation_service:
                from app.generation.models import GenerationRequest
                gen_request = GenerationRequest(
                    query=question,
                    context=context,
                    department=item.get("department"),
                    tier_level=item.get("tier_level")
                )
                gen_response = generation_service.generate_answer(gen_request)
                answer = gen_response.answer
                citations = gen_response.citations
                confidence = gen_response.confidence
            else:
                # Mode B: use primary chunk text as the "oracle answer"
                primary_text = get_primary_chunk_text(item, chunk_lookup)
                sentences = re.split(r'(?<=[.!?])\s+', primary_text)
                answer = " ".join(sentences[:3]) if sentences else ""
                citations = []
                confidence = 0.0

            # Step 3: Evaluate grounding
            is_fallback = "Information not found" in answer

            # Check for expected key terms in answer
            answer_lower = answer.lower()
            expected_terms = _extract_key_terms(primary_id, chunk_lookup) if primary_id else set()
            term_matches = sum(1 for t in expected_terms if t.lower() in answer_lower)

            # Grounding status
            if not is_fallback and confidence >= 0.7:
                status = "grounded"
                grounded_count += 1
            elif not is_fallback and confidence >= 0.4:
                status = "partially_grounded"
                partially_grounded_count += 1
            else:
                status = "unsupported"
                unsupported_count += 1

            # Step 4: Evaluate citation accuracy
            q_citation_total = len(citations)
            q_citation_accurate = 0
            if q_citation_total > 0:
                total_questions_with_citations += 1
                for cit in citations:
                    citation_total_count += 1
                    cit_doc = cit.get("document_name", "")
                    cit_chunk = str(cit.get("chunk_id", ""))
                    # Check if citation matches an expected document
                    if any(expected.lower() in cit_doc.lower() for expected in expected_docs):
                        citation_accurate_count += 1
                        q_citation_accurate += 1
                    elif cit_chunk in expected_chunks:
                        citation_accurate_count += 1
                        q_citation_accurate += 1

            # Track metrics
            total_expected_terms += len(expected_terms)
            matched_terms += term_matches

            if category not in category_metrics:
                category_metrics[category] = {
                    "grounded": 0, "partially_grounded": 0, "unsupported": 0,
                    "citation_total": 0, "citation_accurate": 0,
                    "expected_terms": 0, "matched_terms": 0,
                    "count": 0
                }
            cm = category_metrics[category]
            cm[status.replace("partially_grounded", "partially_grounded")] += 1
            cm["citation_total"] += q_citation_total
            cm["citation_accurate"] += q_citation_accurate
            cm["expected_terms"] += len(expected_terms)
            cm["matched_terms"] += term_matches
            cm["count"] += 1

            detailed_results.append({
                "question": question,
                "category": category,
                "expected_documents": expected_docs,
                "expected_chunks": expected_chunks,
                "generated_answer": answer[:500],
                "citations": citations,
                "confidence": confidence,
                "grounding_status": status,
                "citation_total": q_citation_total,
                "citation_accurate": q_citation_accurate,
                "expected_terms": len(expected_terms),
                "matched_terms": term_matches,
                "term_match_rate": round(term_matches / max(len(expected_terms), 1), 4),
                "retrieved_count": len(context)
            })

        except Exception as e:
            logger.error(f"Error on question {question[:50]}: {e}")
            unsupported_count += 1
            if category not in category_metrics:
                category_metrics[category] = {
                    "grounded": 0, "partially_grounded": 0, "unsupported": 0,
                    "citation_total": 0, "citation_accurate": 0,
                    "expected_terms": 0, "matched_terms": 0, "count": 0
                }
            category_metrics[category]["unsupported"] += 1
            category_metrics[category]["count"] += 1

    # Calculate overall results
    grounding_pct = grounded_count / total_questions * 100 if total_questions > 0 else 0
    partial_pct = partially_grounded_count / total_questions * 100 if total_questions > 0 else 0
    unsupported_pct = unsupported_count / total_questions * 100 if total_questions > 0 else 0
    citation_accuracy = (citation_accurate_count / citation_total_count * 100) if citation_total_count > 0 else 0
    term_completeness = (matched_terms / total_expected_terms * 100) if total_expected_terms > 0 else 0

    results = {
        "overall": {
            "total_questions": total_questions,
            "grounded_percentage": round(grounding_pct, 1),
            "partially_grounded_percentage": round(partial_pct, 1),
            "unsupported_percentage": round(unsupported_pct, 1),
            "citation_accuracy_percentage": round(citation_accuracy, 1),
            "answer_completeness_percentage": round(term_completeness, 1),
            "total_citations": citation_total_count,
            "accurate_citations": citation_accurate_count,
            "total_expected_terms": total_expected_terms,
            "matched_terms": matched_terms,
        },
        "by_category": {},
        "detailed_results": detailed_results
    }

    for cat, cm in category_metrics.items():
        cat_total = cm["count"]
        if cat_total > 0:
            results["by_category"][cat] = {
                "question_count": cat_total,
                "grounded_percentage": round(cm["grounded"] / cat_total * 100, 1),
                "partially_grounded_percentage": round(cm["partially_grounded"] / cat_total * 100, 1),
                "unsupported_percentage": round(cm["unsupported"] / cat_total * 100, 1),
                "citation_accuracy_percentage": round(
                    (cm["citation_accurate"] / max(cm["citation_total"], 1)) * 100, 1
                ),
                "answer_completeness_percentage": round(
                    (cm["matched_terms"] / max(cm["expected_terms"], 1)) * 100, 1
                ),
            }

    return results


def _extract_key_terms(chunk_id: str, chunk_lookup: dict) -> set:
    """Extract key terms from a chunk's text for answer completeness checking."""
    text = chunk_lookup.get(chunk_id, "")
    terms = set()
    terms.update(re.findall(r'\b\d+[\.,]?\d*\s*(?:%|credit|hours?|GPA|dollars?|\$)\b', text, re.I))
    terms.update(re.findall(r'[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+', text))
    for pattern in [r'\b(?:minimum|maximum|required|deadline|policy|process|application)\s+\w+',
                    r'\b\w+\s+(?:requirement|policy|deadline|process|form|fee)\b']:
        terms.update(re.findall(pattern, text, re.I))
    return terms


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Evaluate answer generation quality")
    parser.add_argument("--golden-set", default="evaluation/corpus/REAL_GOLDEN_SET_V3.json")
    parser.add_argument("--chunk-mapping", default="evaluation/corpus/chunk_mapping_extended.json")
    parser.add_argument("--qdrant-path", default="evaluation/corpus/qdrant_storage")
    parser.add_argument("--use-generation", action="store_true",
                        help="Run actual LLM generation (requires working LLM config)")
    parser.add_argument("--output", default="evaluation/reports/answer_eval_report.json")

    args = parser.parse_args()

    results = evaluate_answers(
        golden_set_path=args.golden_set,
        chunk_mapping_path=args.chunk_mapping,
        qdrant_path=args.qdrant_path,
        use_generation=args.use_generation
    )

    output_path = args.output
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w') as f:
        json.dump(results, f, indent=2)

    overall = results["overall"]
    print("\n=== ANSWER EVALUATION RESULTS ===")
    print(f"Total Questions: {overall['total_questions']}")
    print(f"Grounded: {overall['grounded_percentage']}%")
    print(f"Partially Grounded: {overall['partially_grounded_percentage']}%")
    print(f"Unsupported: {overall['unsupported_percentage']}%")
    print(f"Citation Accuracy: {overall['citation_accuracy_percentage']}%")
    print(f"Answer Completeness: {overall['answer_completeness_percentage']}%")
    print(f"Total Citations: {overall['total_citations']}")
    print(f"Accurate Citations: {overall['accurate_citations']}")

    print("\n=== BY CATEGORY ===")
    for cat, m in sorted(results.get("by_category", {}).items()):
        print(f"  {cat}: {m['question_count']} Qs | "
              f"Grounded: {m['grounded_percentage']}% | "
              f"Citation: {m['citation_accuracy_percentage']}% | "
              f"Complete: {m['answer_completeness_percentage']}%")


if __name__ == "__main__":
    main()

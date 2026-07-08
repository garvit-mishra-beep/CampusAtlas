"""Query endpoint with grounded answer generation.

This is the student-facing query endpoint. The tier filter is enforced
server-side from the JWT — clients cannot request a wider tier than their
account allows.

Security:
- Input sanitization actively blocks prompt injection attempts (400).
- Streaming has a hard timeout (120 s) — client cannot hold the connection open.
- Exception detail is never leaked in streaming error events.
"""

import asyncio
import hashlib
import json
import logging
import time
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.core.auth import CurrentUser, get_current_user
from app.core.config import settings
from app.core.metrics import (
    unknown_question_counter,
    record_retrieval_latency,
    record_generation_latency,
    record_confidence,
)
from app.generation.service import create_generation_service
from app.generation.models import GenerationRequest
from app.retrieval.hybrid.hybrid_retriever import HybridRetriever
from app.retrieval.classification.classifier import classify_query
from app.services.input_sanitizer import sanitize_question


logger = logging.getLogger(__name__)

router = APIRouter()
generation_service = create_generation_service()

STREAM_TIMEOUT_SECONDS = 120


class QueryRequest(BaseModel):
    """Request for querying the knowledge base.

    Note: tier_level is intentionally NOT a field. The user's max tier
    is derived from the JWT — clients cannot widen their own access.
    """

    query: str = Field(..., description="The user's question")
    department: Optional[str] = Field(None, description="Department filter")


class QueryResult(BaseModel):
    document_id: str
    document_name: str
    page_number: int
    section_heading: str
    score: float


class QueryResponse(BaseModel):
    query: str
    answer: str
    results: List[QueryResult]
    citations: List[dict]
    retrieval_latency_ms: float
    generation_latency_ms: float
    total_latency_ms: float
    confidence: float
    max_tier_level: int


def _build_filter(user: CurrentUser, department: Optional[str]) -> dict:
    """Build the retriever filter. The tier cap is ALWAYS the user's max."""
    f: dict = {"tier_level": {"$lte": user.max_tier_level}}
    if department:
        f["department"] = department
    return f


@router.post("/query", response_model=QueryResponse)
async def query_documents(
    request: QueryRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    total_start = time.time()

    question, injection_detected = sanitize_question(request.query)
    if injection_detected:
        logger.warning(
            "injection_pattern_blocked",
            extra={"question_hash": hashlib.sha256(question.encode()).hexdigest()},
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Question was rejected by input filter.",
        )

    intent = classify_query(question)
    logger.info("Query classified as '%s'", intent.value)

    if intent.value == "unknown":
        unknown_question_counter.inc()

    retriever = HybridRetriever()
    filter_dict = _build_filter(current_user, request.department)

    retrieval_start = time.time()
    raw_results = await asyncio.get_event_loop().run_in_executor(
        None,
        lambda: retriever.search(query=question, limit=20, filter=filter_dict),
    )
    retrieval_time = (time.time() - retrieval_start) * 1000
    record_retrieval_latency("total", retrieval_time / 1000)

    context = []
    results_for_response = []
    for doc_id, score, payload in raw_results:
        context.append({
            "document_id": doc_id,
            "chunk_id": payload.get("chunk_id", str(doc_id)),
            "document_name": payload.get("document_name", "Unknown"),
            "page_number": payload.get("page_number", 0),
            "section_heading": payload.get("section_heading", ""),
            "content": payload.get("text", ""),
            "score": score,
        })
        results_for_response.append(
            QueryResult(
                document_id=doc_id,
                document_name=payload.get("document_name", "Unknown"),
                page_number=payload.get("page_number", 0),
                section_heading=payload.get("section_heading", ""),
                score=score,
            )
        )

    generation_start = time.time()
    generation_request = GenerationRequest(
        query=question,
        context=context,
        department=request.department,
        tier_level=current_user.max_tier_level,
    )
    generation_response = generation_service.generate_answer(generation_request)
    generation_time = (time.time() - generation_start) * 1000
    record_generation_latency(generation_time / 1000)
    record_confidence(generation_response.confidence)

    total_time = (time.time() - total_start) * 1000

    return QueryResponse(
        query=question,
        answer=generation_response.answer,
        results=results_for_response,
        citations=generation_response.citations,
        retrieval_latency_ms=round(retrieval_time, 2),
        generation_latency_ms=round(generation_time, 2),
        total_latency_ms=round(total_time, 2),
        confidence=generation_response.confidence,
        max_tier_level=current_user.max_tier_level,
    )


@router.post("/query/stream")
async def query_documents_stream(
    request: QueryRequest,
    current_user: CurrentUser = Depends(get_current_user),
):
    """Stream the grounded answer via SSE.

    Has a hard timeout of STREAM_TIMEOUT_SECONDS. Exceptions are logged
    server-side but never leaked to the client.
    """
    async def event_generator():
        total_start = time.time()
        try:
            question, injection_detected = sanitize_question(request.query)
            if injection_detected:
                logger.warning(
                    "injection_pattern_blocked",
                    extra={"question_hash": hashlib.sha256(question.encode()).hexdigest()},
                )
                yield f"data: {json.dumps({'type': 'error', 'data': {'message': 'Question was rejected by input filter.'}})}\n\n"
                return

            retriever = HybridRetriever()
            filter_dict = _build_filter(current_user, request.department)

            raw_results = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: retriever.search(query=question, limit=20, filter=filter_dict),
            )

            context = []
            results_for_response = []
            for doc_id, score, payload in raw_results:
                context.append({
                    "document_id": doc_id,
                    "chunk_id": payload.get("chunk_id", str(doc_id)),
                    "document_name": payload.get("document_name", "Unknown"),
                    "page_number": payload.get("page_number", 0),
                    "section_heading": payload.get("section_heading", ""),
                    "content": payload.get("text", ""),
                    "score": score,
                })
                results_for_response.append({
                    "document_id": doc_id,
                    "document_name": payload.get("document_name", "Unknown"),
                    "page_number": payload.get("page_number", 0),
                    "section_heading": payload.get("section_heading", ""),
                    "score": score,
                })

            generation_request = GenerationRequest(
                query=question,
                context=context,
                department=request.department,
                tier_level=current_user.max_tier_level,
            )

            full_grounded_answer = ""
            stream = generation_service.generate_answer_stream(generation_request)
            while True:
                try:
                    chunk = await asyncio.wait_for(
                        stream.__anext__(), timeout=STREAM_TIMEOUT_SECONDS
                    )
                except StopAsyncIteration:
                    break

                if chunk.text:
                    full_grounded_answer += chunk.text + " "
                    yield f"data: {json.dumps({'type': 'content', 'data': chunk.text})}\n\n"
                if chunk.is_final:
                    total_time = (time.time() - total_start) * 1000
                    final_data = {
                        "type": "complete",
                        "data": {
                            "query": question,
                            "answer": full_grounded_answer.strip(),
                            "results": results_for_response,
                            "citations": chunk.citations or [],
                            "total_latency_ms": round(total_time, 2),
                            "confidence": round(chunk.confidence or 0.0, 2),
                            "max_tier_level": current_user.max_tier_level,
                        },
                    }
                    yield f"data: {json.dumps(final_data)}\n\n"
                    break

        except asyncio.TimeoutError:
            logger.warning("Streaming query timed out")
            yield f"data: {json.dumps({'type': 'error', 'data': {'message': 'Request timed out.'}})}\n\n"
        except Exception:
            logger.exception("Error in streaming query")
            yield f"data: {json.dumps({'type': 'error', 'data': {'message': 'An internal error occurred.'}})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

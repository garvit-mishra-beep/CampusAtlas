"""Data models for generation requests and responses."""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class GenerationRequest(BaseModel):
    """Request for answer generation."""

    query: str = Field(..., description="The user's question")
    context: List[Dict[str, Any]] = Field(
        ...,
        description="Retrieved documents to ground the answer in"
    )
    department: Optional[str] = Field(
        None,
        description="Department filter for context"
    )
    tier_level: Optional[int] = Field(
        None,
        description="Academic level filter (1, 2, or 3)"
    )
    max_tokens: Optional[int] = Field(
        1000,
        description="Maximum tokens to generate"
    )
    temperature: Optional[float] = Field(
        0.1,
        description="Sampling temperature"
    )

    class Config:
        schema_extra = {
            "example": {
                "query": "What are the admission requirements for computer science?",
                "context": [
                    {
                        "document_id": "doc123",
                        "document_name": "Undergraduate Catalog 2023-2024",
                        "page_number": 45,
                        "section_heading": "Admission Requirements",
                        "content": "Computer Science applicants must have a minimum GPA of 3.0...",
                        "score": 0.95
                    }
                ],
                "department": "Computer Science",
                "tier_level": 1
            }
        }


class GenerationResponse(BaseModel):
    """Response from answer generation."""

    answer: str = Field(..., description="The generated answer")
    citations: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Sources cited in the answer"
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence score for the answer"
    )
    processing_time_ms: float = Field(
        ...,
        description="Time taken to generate the answer in milliseconds"
    )
    model_used: Optional[str] = Field(
        None,
        description="Name of the model used for generation"
    )

    class Config:
        schema_extra = {
            "example": {
                "answer": "Computer Science applicants must have a minimum GPA of 3.0 and submit SAT scores.",
                "citations": [
                    {
                        "document_id": "doc123",
                        "document_name": "Undergraduate Catalog 2023-2024",
                        "page_number": 45,
                        "section_heading": "Admission Requirements",
                        "content_snippet": "Computer Science applicants must have a minimum GPA of 3.0...",
                        "relevance_score": 0.95
                    }
                ],
                "confidence": 0.92,
                "processing_time_ms": 1245.67,
                "model_used": "hosted_vllm/meta-llama/Llama-2-7b-chat-hf"
            }
        }


class StreamChunk(BaseModel):
    """A chunk of a streaming response."""

    text: str = Field(..., description="Text chunk")
    is_final: bool = Field(False, description="Whether this is the final chunk")
    citations: Optional[List[Dict[str, Any]]] = Field(
        None,
        description="Citations (only in final chunk)"
    )
    confidence: Optional[float] = Field(
        None,
        description="Confidence score (only in final chunk)"
    )

    class Config:
        schema_extra = {
            "example": {
                "text": "Computer Science applicants must have",
                "is_final": False
            }
        }
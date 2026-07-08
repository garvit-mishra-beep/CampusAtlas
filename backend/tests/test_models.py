"""Tests for the generation models."""

import unittest
from datetime import datetime
from pydantic import ValidationError
from app.generation.models import (
    GenerationRequest,
    GenerationResponse,
    StreamChunk
)


class TestGenerationModels(unittest.TestCase):
    """Test cases for the generation models."""

    def test_generation_request_valid(self):
        """Test creating a valid GenerationRequest."""
        request = GenerationRequest(
            query="What is the capital of France?",
            context=[
                {
                    "document_id": "doc1",
                    "document_name": "World Geography",
                    "page_number": 23,
                    "section_heading": "Capitals",
                    "content": "The capital of France is Paris.",
                    "score": 0.95
                }
            ],
            department="Geography",
            tier_level=1
        )

        self.assertEqual(request.query, "What is the capital of France?")
        self.assertEqual(len(request.context), 1)
        self.assertEqual(request.department, "Geography")
        self.assertEqual(request.tier_level, 1)
        self.assertEqual(request.max_tokens, 1000)  # Default
        self.assertEqual(request.temperature, 0.1)  # Default

    def test_generation_request_defaults(self):
        """Test GenerationRequest with default values."""
        request = GenerationRequest(
            query="What is the capital of France?",
            context=[]
        )

        self.assertEqual(request.query, "What is the capital of France?")
        self.assertEqual(len(request.context), 0)
        self.assertIsNone(request.department)
        self.assertIsNone(request.tier_level)
        self.assertEqual(request.max_tokens, 1000)
        self.assertEqual(request.temperature, 0.1)

    def test_generation_request_invalid_tier_level(self):
        """Test that invalid tier_level values raise validation errors."""
        with self.assertRaises(ValidationError):
            GenerationRequest(
                query="Test query",
                context=[],
                tier_level=5  # Invalid - should be 1, 2, or 3
            )

        with self.assertRaises(ValidationError):
            GenerationRequest(
                query="Test query",
                context=[],
                tier_level=0  # Invalid - should be 1, 2, or 3
            )

        # Valid values should work
        for valid_level in [1, 2, 3]:
            request = GenerationRequest(
                query="Test query",
                context=[],
                tier_level=valid_level
            )
            self.assertEqual(request.tier_level, valid_level)

    def test_generation_response_valid(self):
        """Test creating a valid GenerationResponse."""
        response = GenerationResponse(
            answer="The capital of France is Paris.",
            citations=[
                {
                    "document_id": "doc1",
                    "document_name": "World Geography",
                    "page_number": 23,
                    "section_heading": "Capitals",
                    "content_snippet": "The capital of France is Paris.",
                    "relevance_score": 0.95
                }
            ],
            confidence=0.95,
            processing_time_ms=1250.5,
            model_used="test-model"
        )

        self.assertEqual(response.answer, "The capital of France is Paris.")
        self.assertEqual(len(response.citations), 1)
        self.assertEqual(response.confidence, 0.95)
        self.assertEqual(response.processing_time_ms, 1250.5)
        self.assertEqual(response.model_used, "test-model")

    def test_generation_response_defaults(self):
        """Test GenerationResponse with default values."""
        response = GenerationResponse(
            answer="Test answer",
            citations=[],
            confidence=0.8,
            processing_time_ms=100.0
        )

        self.assertEqual(response.answer, "Test answer")
        self.assertEqual(len(response.citations), 0)
        self.assertEqual(response.confidence, 0.8)
        self.assertEqual(response.processing_time_ms, 100.0)
        self.assertIsNone(response.model_used)

    def test_generation_response_confidence_bounds(self):
        """Test that confidence values are validated."""
        # Valid values
        for valid_confidence in [0.0, 0.5, 1.0]:
            response = GenerationResponse(
                answer="Test",
                citations=[],
                confidence=valid_confidence,
                processing_time_ms=100.0
            )
            self.assertEqual(response.confidence, valid_confidence)

        # Invalid values should raise ValidationError
        with self.assertRaises(ValidationError):
            GenerationResponse(
                answer="Test",
                citations=[],
                confidence=-0.1,  # Below 0
                processing_time_ms=100.0
            )

        with self.assertRaises(ValidationError):
            GenerationResponse(
                answer="Test",
                citations=[],
                confidence=1.1,  # Above 1
                processing_time_ms=100.0
            )

    def test_stream_chunk_valid(self):
        """Test creating a valid StreamChunk."""
        chunk = StreamChunk(
            text="Hello world",
            is_final=False,
            citations=[
                {
                    "document_id": "doc1",
                    "document_name": "Test Doc",
                    "page_number": 1,
                    "section_heading": "Introduction",
                    "content_snippet": "This is a test.",
                    "relevance_score": 0.8
                }
            ]
        )

        self.assertEqual(chunk.text, "Hello world")
        self.assertFalse(chunk.is_final)
        self.assertEqual(len(chunk.citations), 1)

    def test_stream_chunk_defaults(self):
        """Test StreamChunk with default values."""
        chunk = StreamChunk(text="Hello world")

        self.assertEqual(chunk.text, "Hello world")
        self.assertFalse(chunk.is_final)  # Default
        self.assertIsNone(chunk.citations)  # Default

    def test_stream_chunk_final(self):
        """Test a final stream chunk."""
        chunk = StreamChunk(
            text="",
            is_final=True,
            citations=[]
        )

        self.assertEqual(chunk.text, "")
        self.assertTrue(chunk.is_final)
        self.assertEqual(len(chunk.citations), 0)


if __name__ == "__main__":
    unittest.main()
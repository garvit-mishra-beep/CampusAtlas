"""End-to-end tests for the query endpoint with generation."""

import asyncio
import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
import json

from app.main import app
from app.generation.service import GenerationService
from app.generation.grounding import GroundingVerifier


class TestQueryEndpoint(unittest.TestCase):
    """Test cases for the query endpoint with generation."""

    def setUp(self):
        """Set up test fixtures."""
        self.client = TestClient(app)
        self.sample_query = {
            "query": "What are the admission requirements for computer science?",
            "department": "Computer Science",
            "tier_level": 1
        }

    @patch('app.retrieval.hybrid.hybrid_retriever.HybridRetriever.search')
    @patch('litellm.completion')
    def test_query_endpoint_with_generation(self, mock_completion, mock_search):
        """Test the query endpoint with mocked retrieval and generation."""
        # Mock the retrieval response
        mock_search.return_value = [
            (
                "doc123",
                0.95,
                {
                    "document_name": "Undergraduate Catalog 2023-2024",
                    "page_number": 45,
                    "section_heading": "Admission Requirements",
                    "text": "Computer Science applicants must have a minimum GPA of 3.0 and submit SAT scores."
                }
            )
        ]

        # Mock the LLM response
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Computer Science applicants must have a minimum GPA of 3.0 and submit SAT scores."
        mock_completion.return_value = mock_response

        # Make the request
        response = self.client.post("/query", json=self.sample_query)

        # Assertions
        self.assertEqual(response.status_code, 200)
        data = response.json()

        # Check response structure
        self.assertIn("query", data)
        self.assertIn("answer", data)
        self.assertIn("results", data)
        self.assertIn("citations", data)
        self.assertIn("retrieval_latency_ms", data)
        self.assertIn("generation_latency_ms", data)
        self.assertIn("grounding_latency_ms", data)
        self.assertIn("total_latency_ms", data)
        self.assertIn("confidence", data)

        # Check that we got an answer
        self.assertIsInstance(data["answer"], str)
        self.assertGreater(len(data["answer"]), 0)

        # Check that we got results
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(data["results"][0]["document_name"], "Undergraduate Catalog 2023-2024")

        # Check that we got citations
        self.assertGreater(len(data["citations"]), 0)

        # Check that latencies are present
        self.assertIsInstance(data["retrieval_latency_ms"], (int, float))
        self.assertIsInstance(data["generation_latency_ms"], (int, float))
        self.assertIsInstance(data["grounding_latency_ms"], (int, float))
        self.assertIsInstance(data["total_latency_ms"], (int, float))
        self.assertIsInstance(data["confidence"], (int, float))

    def test_query_endpoint_unknown_answer(self):
        """Test the query endpoint when no relevant information is found."""
        sample_query = {
            "query": "Who won the FIFA World Cup?",
            "department": "Sports",
            "tier_level": 2
        }

        with patch('app.retrieval.hybrid.hybrid_retriever.HybridRetriever.search') as mock_search:
            # Mock empty retrieval response
            mock_search.return_value = []

            response = self.client.post("/query", json=sample_query)

            self.assertEqual(response.status_code, 200)
            data = response.json()

            # Should return the default message
            self.assertEqual(
                data["answer"],
                "Information not found in the university knowledge base."
            )

            # Should have empty results and citations
            self.assertEqual(len(data["results"]), 0)
            self.assertEqual(len(data["citations"]), 0)

            # Confidence should be low
            self.assertLess(data["confidence"], 0.5)

    @patch('app.retrieval.hybrid.hybrid_retriever.HybridRetriever.search')
    @patch('litellm.completion')
    def test_query_endpoint_streaming(self, mock_completion, mock_search):
        """Test the streaming query endpoint."""
        # Mock the retrieval response
        mock_search.return_value = [
            (
                "doc123",
                0.95,
                {
                    "document_name": "Undergraduate Catalog 2023-2024",
                    "page_number": 45,
                    "section_heading": "Admission Requirements",
                    "text": "Computer Science applicants must have a minimum GPA of 3.0."
                }
            )
        ]

        # Mock the LLM streaming response
        mock_chunk1 = MagicMock()
        mock_chunk1.choices = [MagicMock()]
        mock_chunk1.choices[0].delta.content = "Computer Science"

        mock_chunk2 = MagicMock()
        mock_chunk2.choices = [MagicMock()]
        mock_chunk2.choices[0].delta.content = " applicants"

        mock_chunk3 = MagicMock()
        mock_chunk3.choices = [MagicMock()]
        mock_chunk3.choices[0].delta.content = " must have a minimum GPA of 3.0."

        mock_completion.return_value = iter([mock_chunk1, mock_chunk2, mock_chunk3])

        # Make the request
        response = self.client.post("/query/stream", json=self.sample_query)

        # Assertions
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "text/event-stream; charset=utf-8")

        # In a real test, we would parse the SSE stream
        # For now, we just check that we got a response

    def test_query_endpoint_validation_error(self):
        """Test that invalid tier_level returns validation error."""
        invalid_query = {
            "query": "What is the capital of France?",
            "department": "Geography",
            "tier_level": 5  # Invalid tier level
        }

        response = self.client.post("/query", json=invalid_query)
        self.assertEqual(response.status_code, 422)  # Validation error


class TestGenerationService(unittest.TestCase):
    """Test cases for the generation service."""

    def setUp(self):
        """Set up test fixtures."""
        self.service = GenerationService(
            model_name="test-model",
            grounding_threshold=0.5
        )

    def test_service_initialization(self):
        """Test that the service initializes correctly."""
        self.assertEqual(self.service.model_name, "test-model")
        self.assertEqual(self.service.grounding_verifier.similarity_threshold, 0.5)

    @patch('litellm.completion')
    def test_generate_answer(self, mock_completion):
        """Test the generate_answer method."""
        # Mock the LLM response
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "The answer is 42."
        mock_completion.return_value = mock_response

        # Create a request
        request = MagicMock()
        request.query = "What is the answer to life?"
        request.context = [
            {
                "document_id": "doc1",
                "document_name": "Book of Answers",
                "page_number": 1,
                "section_heading": "Philosophy",
                "content": "The answer to life is 42.",
                "score": 0.9
            }
        ]
        request.department = None
        request.tier_level = None

        # Call the method
        response = self.service.generate_answer(request)

        # Assertions
        self.assertIsInstance(response, MagicMock.__bases__[0])  # GenerationResponse
        self.assertEqual(response.answer, "The answer is 42.")
        self.assertGreater(response.confidence, 0.5)
        self.assertGreater(len(response.citations), 0)


if __name__ == "__main__":
    unittest.main()
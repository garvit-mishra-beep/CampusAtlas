"""Tests for the prompt builder."""

import unittest
from app.generation.prompt_builder import PromptBuilder


class TestPromptBuilder(unittest.TestCase):
    """Test cases for the PromptBuilder class."""

    def setUp(self):
        """Set up test fixtures."""
        self.builder = PromptBuilder()

    def test_build_qa_prompt_basic(self):
        """Test building a basic QA prompt."""
        query = "What is the capital of France?"
        context = [
            {
                "document_name": "World Geography",
                "page_number": 23,
                "section_heading": "European Capitals",
                "content": "The capital of France is Paris."
            }
        ]

        prompt = self.builder.build_qa_prompt(query, context)

        # Check that the query is in the prompt
        self.assertIn(query, prompt)

        # Check that context information is in the prompt
        self.assertIn("World Geography", prompt)
        self.assertIn("Page: 23", prompt)
        self.assertIn("Section: European Capitals", prompt)
        self.assertIn("The capital of France is Paris.", prompt)

        # Check that the system prompt elements are present
        self.assertIn("Use ONLY supplied evidence", prompt)
        self.assertIn("Information not found in the university knowledge base.", prompt)

    def test_build_qa_prompt_with_filters(self):
        """Test building a QA prompt with department and tier level filters."""
        query = "What is the capital of France?"
        context = [
            {
                "document_name": "World Geography",
                "page_number": 23,
                "section_heading": "European Capitals",
                "content": "The capital of France is Paris."
            }
        ]

        prompt = self.builder.build_qa_prompt(
            query,
            context,
            department="Geography",
            tier_level=2
        )

        # The filters don't affect the prompt content directly, but they're passed through
        # We mainly want to ensure the function doesn't break
        self.assertIn(query, prompt)
        self.assertIn("World Geography", prompt)

    def test_build_qa_prompt_multiple_sources(self):
        """Test building a QA prompt with multiple sources."""
        query = "What is the capital of France?"
        context = [
            {
                "document_name": "World Geography",
                "page_number": 23,
                "section_heading": "European Capitals",
                "content": "The capital of France is Paris."
            },
            {
                "document_name": "European History",
                "page_number": 12,
                "section_heading": "France",
                "content": "Paris has been the capital of France since the 10th century."
            }
        ]

        prompt = self.builder.build_qa_prompt(query, context)

        # Should contain both sources
        self.assertIn("World Geography", prompt)
        self.assertIn("European History", prompt)
        self.assertIn("Page: 23", prompt)
        self.assertIn("Page: 12", prompt)
        self.assertIn("Section: European Capitals", prompt)
        self.assertIn("Section: France", prompt)
        self.assertIn("The capital of France is Paris.", prompt)
        self.assertIn("Paris has been the capital of France since the 10th century.", prompt)

        # Should have multiple source markers
        self.assertIn("[Source 1]", prompt)
        self.assertIn("[Source 2]", prompt)

    def test_build_extractive_prompt(self):
        """Test building an extractive QA prompt."""
        query = "What is the capital of France?"
        context = [
            {
                "document_name": "World Geography",
                "page_number": 23,
                "section_heading": "European Capitals",
                "content": "The capital of France is Paris."
            }
        ]

        prompt = self.builder.build_extractive_prompt(query, context)

        # Should contain the query and context
        self.assertIn(query, prompt)
        self.assertIn("World Geography", prompt)
        self.assertIn("The capital of France is Paris.", prompt)

        # Should contain extractive instructions
        self.assertIn("extracts answers directly", prompt)
        self.assertIn("Information not found in the university knowledge base.", prompt)

    def test_build_qa_prompt_empty_context(self):
        """Test building a QA prompt with empty context."""
        query = "What is the meaning of life?"
        context = []

        prompt = self.builder.build_qa_prompt(query, context)

        # Should still contain the query and system prompt
        self.assertIn(query, prompt)
        self.assertIn("Use ONLY supplied evidence", prompt)
        self.assertIn("Information not found in the university knowledge base.", prompt)
        # Should not contain any source information
        self.assertNotIn("[Source", prompt)

    def test_build_qa_prompt_special_characters(self):
        """Test building a prompt with special characters in the query and content."""
        query = "What is the meaning of life? (Answer: 42)"
        context = [
            {
                "document_name": "Book of Answers",
                "page_number": 1,
                "section_heading": "Philosophy & Religion",
                "content": "The answer to life, the universe, and everything is 42 (in base 10)."
            }
        ]

        prompt = self.builder.build_qa_prompt(query, context)

        # Should handle special characters correctly
        self.assertIn(query, prompt)
        self.assertIn("Book of Answers", prompt)
        self.assertIn("Philosophy & Religion", prompt)
        self.assertIn("answer to life, the universe, and everything is 42", prompt)


if __name__ == "__main__":
    unittest.main()
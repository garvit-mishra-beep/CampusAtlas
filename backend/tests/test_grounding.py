"""Tests for the grounding verifier."""

import unittest
from app.generation.grounding import GroundingVerifier


class TestGroundingVerifier(unittest.TestCase):
    """Test cases for the GroundingVerifier class."""

    def setUp(self):
        """Set up test fixtures."""
        self.verifier = GroundingVerifier(similarity_threshold=0.5)

    def test_init(self):
        """Test initialization."""
        self.assertEqual(self.verifier.similarity_threshold, 0.5)

    def test_split_into_sentences(self):
        """Test sentence splitting."""
        text = "Hello world. How are you? I am fine!"
        sentences = self.verifier._split_into_sentences(text)
        self.assertEqual(len(sentences), 3)
        self.assertEqual(sentences[0], "Hello world.")
        self.assertEqual(sentences[1], "How are you?")
        self.assertEqual(sentences[2], "I am fine!")

        # Test with extra whitespace
        text = "Hello world.   How are you?\n\nI am fine!"
        sentences = self.verifier._split_into_sentences(text)
        self.assertEqual(len(sentences), 3)
        self.assertEqual(sentences[0], "Hello world.")
        self.assertEqual(sentences[1], "How are you?")
        self.assertEqual(sentences[2], "I am fine!")

    def test_calculate_similarity(self):
        """Test similarity calculation."""
        # Identical strings
        self.assertEqual(
            self.verifier._calculate_similarity("hello world", "hello world"),
            1.0
        )

        # Completely different strings
        self.assertLess(
            self.verifier._calculate_similarity("hello world", "foo bar"),
            0.5
        )

        # Similar strings
        similarity = self.verifier._calculate_similarity(
            "The cat sat on the mat",
            "The cat sat on the mat."
        )
        self.assertGreater(similarity, 0.8)

    def test_is_sentence_grounded_exact_match(self):
        """Test grounding detection with exact match."""
        sentence = "The capital of France is Paris."
        source_texts = ["The capital of France is Paris."]
        source_map = [{"index": 0, "sentence": "The capital of France is Paris.", "metadata": {}}]

        is_grounded, index = self.verifier._is_sentence_grounded(sentence, source_texts, source_map)
        self.assertTrue(is_grounded)
        self.assertEqual(index, 0)

    def test_is_sentence_grounded_partial_match(self):
        """Test grounding detection with partial match."""
        sentence = "The capital of France is Paris."
        source_texts = ["Paris is the capital of France."]
        source_map = [{"index": 0, "sentence": "Paris is the capital of France.", "metadata": {}}]

        is_grounded, index = self.verifier._is_sentence_grounded(sentence, source_texts, source_map)
        # With our similarity threshold of 0.5, this should be grounded
        self.assertTrue(is_grounded)
        self.assertIsNotNone(index)

    def test_is_sentence_grounded_no_match(self):
        """Test grounding detection with no match."""
        sentence = "The capital of Germany is Berlin."
        source_texts = ["The capital of France is Paris."]
        source_map = [{"index": 0, "sentence": "The capital of France is Paris.", "metadata": {}}]

        is_grounded, index = self.verifier._is_sentence_grounded(sentence, source_texts, source_map)
        self.assertFalse(is_grounded)
        self.assertIsNone(index)

    def test_verify_answer_grounded(self):
        """Test verifying a fully grounded answer."""
        answer = "The capital of France is Paris."
        sources = [
            {
                "content": "The capital of France is Paris. It is known for the Eiffel Tower.",
                "document_name": "World Geography",
                "page_number": 23,
                "section_heading": "Capitals"
            }
        ]

        grounded_answer, used_sources = self.verifier.verify_answer(answer, sources)
        self.assertIn("capital of France is Paris", grounded_answer)
        self.assertGreater(len(used_sources), 0)

    def test_verify_answer_partially_ungrounded(self):
        """Test verifying a partially ungrounded answer."""
        answer = "The capital of France is Paris. It has a population of 2 million."
        sources = [
            {
                "content": "The capital of France is Paris. It is known for the Eiffel Tower.",
                "document_name": "World Geography",
                "page_number": 23,
                "section_heading": "Capitals"
            }
        ]

        grounded_answer, used_sources = self.verifier.verify_answer(answer, sources)
        # The second sentence should be removed as it's not grounded
        self.assertIn("capital of France is Paris", grounded_answer)
        self.assertNotIn("population of 2 million", grounded_answer)
        self.assertGreater(len(used_sources), 0)

    def test_verify_answer_ungrounded(self):
        """Test verifying a completely ungrounded answer."""
        answer = "The capital of France is Berlin."
        sources = [
            {
                "content": "The capital of France is Paris. It is known for the Eiffel Tower.",
                "document_name": "World Geography",
                "page_number": 23,
                "section_heading": "Capitals"
            }
        ]

        grounded_answer, used_sources = self.verifier.verify_answer(answer, sources)
        # Should return the default message
        self.assertEqual(
            grounded_answer,
            "Information not found in the university knowledge base."
        )
        self.assertEqual(len(used_sources), 0)

    def test_extract_citations_explicit(self):
        """Test extracting explicit citations."""
        answer = "The capital of France is Paris [Source 1]."
        sources = [
            {
                "document_id": "doc1",
                "document_name": "World Geography",
                "page_number": 23,
                "section_heading": "Capitals",
                "content": "The capital of France is Paris.",
                "score": 0.95
            }
        ]

        citations = self.verifier.extract_citations(answer, sources)
        self.assertEqual(len(citations), 1)
        self.assertEqual(citations[0]["document_name"], "World Geography")

    def test_extract_citations_implicit(self):
        """Test extracting implicit citations through content matching."""
        answer = "The capital of France is Paris."
        sources = [
            {
                "document_id": "doc1",
                "document_name": "World Geography",
                "page_number": 23,
                "section_heading": "Capitals",
                "content": "The capital of France is Paris. It is known for the Eiffel Tower.",
                "score": 0.95
            }
        ]

        citations = self.verifier.extract_citations(answer, sources)
        # Should find the source through content matching
        self.assertGreater(len(citations), 0)

    def test_extract_citations_no_match(self):
        """Test extracting citations when there's no match."""
        answer = "The capital of Germany is Berlin."
        sources = [
            {
                "document_id": "doc1",
                "document_name": "World Geography",
                "page_number": 23,
                "section_heading": "Capitals",
                "content": "The capital of France is Paris.",
                "score": 0.95
            }
        ]

        citations = self.verifier.extract_citations(answer, sources)
        # Should find no citations
        self.assertEqual(len(citations), 0)


if __name__ == "__main__":
    unittest.main()
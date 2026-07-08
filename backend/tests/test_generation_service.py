"""Tests for the generation service initialization and basic functionality."""

import unittest
from unittest.mock import patch, MagicMock
from app.generation.service import GenerationService, create_generation_service
from app.core.config import settings


class TestGenerationService(unittest.TestCase):
    """Test cases for the GenerationService class."""

    def setUp(self):
        """Set up test fixtures."""
        self.service = GenerationService()

    def test_initialization(self):
        """Test that the service initializes with default values from settings."""
        self.assertEqual(self.service.model_name, settings.GENERATION_MODEL)
        self.assertEqual(self.service.api_base, settings.GENERATION_API_BASE)
        self.assertEqual(self.service.api_key, settings.GENERATION_API_KEY)
        self.assertEqual(self.service.grounding_threshold, settings.GROUNDING_THRESHOLD)
        self.assertEqual(self.service.temperature, settings.GENERATION_TEMPERATURE)
        self.assertEqual(self.service.max_tokens, settings.GENERATION_MAX_TOKENS)
        self.assertIsNotNone(self.service.grounding_verifier)
        self.assertIsNotNone(self.service.prompt_builder)

    def test_initialization_with_parameters(self):
        """Test that the service accepts override parameters."""
        service = GenerationService(
            model_name="test/model",
            api_base="http://test.example.com",
            api_key="test-key",
            grounding_threshold=0.8
        )

        self.assertEqual(service.model_name, "test/model")
        self.assertEqual(service.api_base, "http://test.example.com")
        self.assertEqual(service.api_key, "test-key")
        self.assertEqual(service.grounding_threshold, 0.8)
        # Temperature and max_tokens should still come from settings
        self.assertEqual(service.temperature, settings.GENERATION_TEMPERATURE)
        self.assertEqual(service.max_tokens, settings.GENERATION_MAX_TOKENS)

    def test_is_available_success(self):
        """Test that is_available returns True when the service is working."""
        with patch('app.generation.service.completion') as mock_completion:
            # Mock a successful response
            mock_response = MagicMock()
            mock_response.choices = [MagicMock()]
            mock_response.choices[0].message.content = "test"
            mock_completion.return_value = mock_response

            self.assertTrue(self.service.is_available())

    def test_is_available_failure(self):
        """Test that is_available returns False when the service is not working."""
        with patch('app.generation.service.completion') as mock_completion:
            # Mock an exception
            mock_completion.side_effect = Exception("Connection error")

            self.assertFalse(self.service.is_available())

    def test_create_generation_service_factory(self):
        """Test the factory function."""
        service = create_generation_service()
        self.assertIsInstance(service, GenerationService)
        self.assertEqual(service.model_name, settings.GENERATION_MODEL)


if __name__ == "__main__":
    unittest.main()
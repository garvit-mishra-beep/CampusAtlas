"""Main generation service for producing grounded answers."""

import asyncio
import logging
import time
from typing import List, Dict, Any, Optional, AsyncGenerator
import litellm
from litellm import completion

from app.core.config import settings
from app.core.metrics import (
    generation_latency_seconds,
    prompt_length_chars,
    completion_length_tokens,
    grounding_verification_time,
    citation_extraction_time,
    confidence_score,
    fallback_responses_total,
)
from app.generation.prompt_builder import PromptBuilder
from app.generation.grounding import GroundingVerifier
from app.generation.models import GenerationRequest, GenerationResponse, StreamChunk

logger = logging.getLogger(__name__)


class GenerationService:
    """Service for generating grounded answers from retrieved context."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        api_base: Optional[str] = None,
        api_key: Optional[str] = None,
        grounding_threshold: Optional[float] = None
    ):
        """
        Initialize the generation service.

        Args:
            model_name: Name of the model to use (from settings if None)
            api_base: Base URL for API (from settings if None)
            api_key: API key (from settings if None)
            grounding_threshold: Threshold for grounding (from settings if None)
        """
        # Use settings as defaults
        self.model_name = model_name or settings.GENERATION_MODEL
        self.api_base = api_base or settings.GENERATION_API_BASE
        self.api_key = api_key or settings.GENERATION_API_KEY
        self.grounding_threshold = grounding_threshold or settings.GROUNDING_THRESHOLD
        self.temperature = settings.GENERATION_TEMPERATURE
        self.max_tokens = settings.GENERATION_MAX_TOKENS

        # Initialize components
        self.grounding_verifier = GroundingVerifier(
            similarity_threshold=self.grounding_threshold
        )
        self.prompt_builder = PromptBuilder()

        # Configure LiteLLM
        if self.api_base:
            litellm.api_base = self.api_base
        if self.api_key:
            litellm.api_key = self.api_key

        logger.info(
            f"Initialized GenerationService with model: {self.model_name}, "
            f"grounding threshold: {self.grounding_threshold}"
        )

    def generate_answer(
        self,
        request: GenerationRequest
    ) -> GenerationResponse:
        """
        Generate a grounded answer from the provided context.

        Args:
            request: Generation request containing query and context

        Returns:
            GenerationResponse with the grounded answer and metadata
        """
        start_time = time.time()

        try:
            # Build the prompt
            prompt = self.prompt_builder.build_qa_prompt(
                query=request.query,
                context=request.context,
                department=request.department,
                tier_level=request.tier_level
            )

            # Log prompt details (truncated for brevity)
            logger.debug(
                f"Generated prompt ({len(prompt)} chars): {prompt[:200]}..."
            )

            # Record prompt length
            prompt_length_chars.observe(len(prompt))

            # Generate completion
            response = completion(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                max_seconds=30,  # Timeout after 30 seconds
                max_tokens=request.max_tokens or self.max_tokens,
                temperature=request.temperature or self.temperature,
                stream=False
            )

            # Extract generated text
            generated_text = response.choices[0].message.content.strip()

            # Record completion length (approximate tokens as chars/4)
            completion_length_tokens.observe(max(1, len(generated_text) // 4))

            # Ground the answer
            grounding_start = time.time()
            grounded_answer, used_sources = self.grounding_verifier.verify_answer(
                answer=generated_text,
                sources=request.context
            )
            grounding_time = time.time() - grounding_start
            grounding_verification_time.observe(grounding_time)

            # Calculate confidence
            confidence = self._calculate_confidence(
                generated_text, grounded_answer, request.context, used_sources
            )
            confidence_score.observe(confidence)

            # Extract citations
            citation_start = time.time()
            citations = self.grounding_verifier.extract_citations(
                answer=grounded_answer,
                sources=request.context
            )
            citation_extraction_time.observe(time.time() - citation_start)

            # Prepare response
            total_time = time.time() - start_time
            generation_latency_seconds.observe(total_time)

            if grounded_answer == "Information not found in the university knowledge base.":
                fallback_responses_total.inc()

            gen_response = GenerationResponse(
                answer=grounded_answer,
                citations=citations,
                confidence=confidence,
                processing_time_ms=round(total_time * 1000, 2)
            )

            logger.info(
                f"Generated answer in {total_time*1000:.2f}ms "
                f"(grounding: {grounding_time*1000:.2f}ms, "
                f"confidence: {confidence:.2f})"
            )
            return gen_response

        except Exception as e:
            logger.error(f"Error generating answer: {str(e)}", exc_info=True)
            # Return safe fallback
            processing_time = time.time() - start_time
            return GenerationResponse(
                answer="Information not found in the university knowledge base.",
                citations=[],
                confidence=0.0,
                processing_time_ms=round(processing_time * 1000, 2)
            )

    async def generate_answer_async(
        self,
        request: GenerationRequest
    ) -> GenerationResponse:
        """
        Asynchronously generate a grounded answer.

        Args:
            request: Generation request containing query and context

        Returns:
            GenerationResponse with the grounded answer and metadata
        """
        # For now, delegate to synchronous version
        # In production, we would use async LiteLLM calls
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.generate_answer, request)

    async def generate_answer_stream(
        self,
        request: GenerationRequest
    ) -> AsyncGenerator[StreamChunk, None]:
        """
        Generate a grounded answer as a stream of chunks.

        Buffers all raw LLM tokens, grounds the complete response,
        then yields grounded text chunks followed by final metadata.

        Args:
            request: Generation request containing query and context

        Yields:
            StreamChunk objects representing parts of the response
        """
        start_time = time.time()

        try:
            # Build the prompt
            prompt = self.prompt_builder.build_qa_prompt(
                query=request.query,
                context=request.context,
                department=request.department,
                tier_level=request.tier_level
            )

            logger.debug(
                f"Generated prompt ({len(prompt)} chars): {prompt[:200]}..."
            )

            # Phase 1: Buffer all raw LLM tokens (do NOT yield ungrounded text)
            loop = asyncio.get_event_loop()

            def _buffer_llm_output() -> str:
                response = completion(
                    model=self.model_name,
                    messages=[{"role": "user", "content": prompt}],
                    max_seconds=30,
                    max_tokens=request.max_tokens or self.max_tokens,
                    temperature=request.temperature or self.temperature,
                    stream=True
                )
                full = ""
                for chunk in response:
                    if hasattr(chunk, 'choices') and len(chunk.choices) > 0:
                        delta = chunk.choices[0].delta
                        if hasattr(delta, 'content') and delta.content is not None:
                            full += delta.content
                return full

            full_response = await loop.run_in_executor(None, _buffer_llm_output)

            # Phase 2: Ground the complete response
            grounding_start = time.time()
            grounded_answer, used_sources = self.grounding_verifier.verify_answer(
                answer=full_response,
                sources=request.context
            )
            grounding_time = time.time() - grounding_start

            # Calculate confidence
            confidence = self._calculate_confidence(
                full_response, grounded_answer, request.context, used_sources
            )

            # Extract citations
            citations = self.grounding_verifier.extract_citations(
                answer=grounded_answer,
                sources=request.context
            )

            # Phase 3: Yield grounded answer as sentence-level text chunks
            if grounded_answer and grounded_answer.strip():
                for sentence in self.grounding_verifier._split_into_sentences(grounded_answer):
                    if sentence.strip():
                        yield StreamChunk(
                            text=sentence.strip(),
                            is_final=False
                        )

            # Phase 4: Yield final chunk with metadata
            total_time = time.time() - start_time
            yield StreamChunk(
                text="",
                is_final=True,
                citations=citations,
                confidence=confidence
            )

            logger.info(
                f"Streamed grounded response in {total_time*1000:.2f}ms "
                f"(grounding: {grounding_time*1000:.2f}ms, "
                f"confidence: {confidence:.2f})"
            )

        except Exception as e:
            logger.error(f"Error in streaming generation: {str(e)}", exc_info=True)
            yield StreamChunk(
                text="",
                is_final=True,
                citations=[],
                confidence=0.0
            )

    def _calculate_confidence(
        self,
        raw_answer: str,
        grounded_answer: str,
        sources: List[Dict[str, Any]],
        used_sources: List[Dict[str, Any]]
    ) -> float:
        """
        Calculate a confidence score for the generated answer.

        Args:
            raw_answer: The original generated answer
            grounded_answer: The grounded version of the answer
            sources: All source documents
            used_sources: Sources that were determined to be used

        Returns:
            Confidence score between 0 and 1
        """
        if not raw_answer or not grounded_answer:
            return 0.0

        # If the grounded answer is the fallback response, return low confidence
        if grounded_answer == "Information not found in the university knowledge base.":
            return 0.1  # Small confidence for correctly identifying lack of info

        # Base confidence on how much of the original answer was retained
        retention_ratio = len(grounded_answer) / max(len(raw_answer), 1)

        # Factor in source utilization
        source_utilization = len(used_sources) / max(len(sources), 1) if sources else 0

        # Combine factors (weighted average)
        # 60% weight on retention, 40% on source utilization
        confidence = (0.6 * min(retention_ratio, 1.0)) + (0.4 * min(source_utilization, 1.0))

        # Ensure bounds
        return max(0.0, min(1.0, confidence))

    def is_available(self) -> bool:
        """
        Check if the generation service is available.

        Returns:
            True if the service can generate responses
        """
        try:
            # Try a simple completion to verify connectivity
            response = completion(
                model=self.model_name,
                messages=[{"role": "user", "content": "test"}],
                max_tokens=1,
                temperature=0.0,
                timeout=10
            )
            return True
        except Exception as e:
            logger.warning(f"Generation service not available: {str(e)}")
            return False


# Factory function for easy instantiation
def create_generation_service() -> GenerationService:
    """
    Create a generation service instance using settings from config.

    Returns:
        Configured GenerationService instance
    """
    return GenerationService()
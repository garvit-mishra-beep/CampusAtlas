"""Structural chunker that respects sentence boundaries."""

import re
import nltk
from typing import List, Optional

from .base import BaseChunker
from .models import Chunk


class StructuralChunker(BaseChunker):
    """Chunks text while respecting sentence boundaries and sections."""

    def __init__(self, max_tokens: int = 600, target_tokens: int = 512):
        self.max_tokens = max_tokens
        self.target_tokens = target_tokens
        # Ensure punkt tokenizer is available
        try:
            nltk.data.find("tokenizers/punkt")
        except LookupError:
            nltk.download("punkt")

    async def chunk(
        self,
        text: str,
        document_id: str,
        document_name: str,
        metadata: dict,
    ) -> List[Chunk]:
        """
        Chunk text into sentences, grouping until reaching target size.

        Args:
            text: Raw text from document.
            document_id: Document ID.
            document_name: Document filename.
            metadata: Contains page_number, section_heading, etc.

        Returns:
            List of chunks.
        """
        # Simple sentence tokenization
        sentences = nltk.sent_tokenize(text)
        chunks: List[Chunk] = []
        current_chunk: List[str] = []
        current_length = 0

        # Approximate token count: 1 token ~= 0.75 words (English)
        def estimate_tokens(text_str: str) -> int:
            words = len(text_str.split())
            return int(words / 0.75)  # rough approximation

        for i, sentence in enumerate(sentences):
            sent_tokens = estimate_tokens(sentence)
            # If adding this sentence exceeds max, finalize current chunk
            if current_length + sent_tokens > self.max_tokens and current_chunk:
                chunk_text = " ".join(current_chunk)
                chunk = self._create_chunk(
                    chunk_text,
                    document_id,
                    document_name,
                    len(chunks),  # chunk_index=len(chunks),
                    metadata,
                )
                chunks.append(chunk)
                # Start new chunk with overlap: keep last sentence
                overlap_sentence = current_chunk[-1] if current_chunk else ""
                current_chunk = [overlap_sentence, sentence] if overlap_sentence else [sentence]
                current_length = estimate_tokens(" ".join(current_chunk))
            else:
                current_chunk.append(sentence)
                current_length += sent_tokens

        # Add final chunk
        if current_chunk:
            chunk_text = " ".join(current_chunk)
            chunk = self._create_chunk(
                chunk_text,
                document_id,
                document_name,
                len(chunks),
                metadata,
            )
            chunks.append(chunk)

        # Merge orphan tails (< 80 words) with their parent chunk
        merged = []
        for c in chunks:
            wc = len(c.content.split())
            if merged and wc < 80:
                merged[-1].content += " " + c.content
                merged[-1].token_count = self._estimate_token_count(merged[-1].content)
            else:
                merged.append(c)
        return merged

    def _create_chunk(
        self,
        text: str,
        document_id: str,
        document_name: str,
        chunk_index: int,
        metadata: dict,
    ) -> Chunk:
        """Create a Chunk object."""
        import uuid

        return Chunk(
            chunk_id=str(uuid.uuid4()),
            document_id=document_id,
            document_name=document_name,
            page_number=metadata.get("page_number", 1),
            section_heading=metadata.get("section_heading"),
            chunk_type="text",
            tier_level=metadata.get("tier_level", 1),
            department=metadata.get("department", "Unknown"),
            content=text,
            token_count=self._estimate_token_count(text),
        )

    def _estimate_token_count(self, text: str) -> int:
        words = len(text.split())
        return int(words / 0.75)
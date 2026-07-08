"""Grounding verification for generated answers with NLTK-based sentence splitting and citation enrichment."""

import re
import logging
from typing import List, Dict, Any, Set, Tuple, Optional
from difflib import SequenceMatcher

import nltk
from nltk.tokenize import sent_tokenize

logger = logging.getLogger(__name__)

# Ensure NLTK punkt tokenizer is available
try:
    sent_tokenize("Test.")
except LookupError:
    nltk.download('punkt', quiet=True)


class GroundingError(Exception):
    """Exception raised when grounding validation fails."""
    pass


class GroundingVerifier:
    """Verifies that generated answers are grounded in source content."""

    def __init__(self, similarity_threshold: float = 0.7):
        """
        Initialize the grounding verifier.

        Args:
            similarity_threshold: Minimum similarity score (0-1) to consider
                                a sentence grounded
        """
        self.similarity_threshold = similarity_threshold

    def verify_answer(
        self,
        answer: str,
        sources: List[Dict[str, Any]]
    ) -> tuple[str, List[Dict[str, Any]]]:
        """
        Verify that an answer is grounded in the provided sources.

        Args:
            answer: The generated answer text
            sources: List of source documents used for generation

        Returns:
            Tuple of (verified_answer, used_sources)
            Where verified_answer may have ungrounded sentences removed
        """
        if not answer.strip():
            return "Information not found in the university knowledge base.", []

        # Split answer into sentences using NLTK
        sentences = self._split_into_sentences(answer)
        if not sentences:
            return "Information not found in the university knowledge base.", []

        # Prepare source content for comparison
        source_texts = []
        source_map = []  # Maps index to source metadata

        for i, source in enumerate(sources):
            content = source.get("content", "").strip()
            if content:
                # Split source into sentences for finer-grained matching
                source_sentences = self._split_into_sentences(content)
                for sent in source_sentences:
                    if len(sent.strip()) > 10:  # Ignore very short sentences
                        source_texts.append(sent.strip())
                        source_map.append({
                            "index": i,
                            "sentence": sent,
                            "metadata": source
                        })

        if not source_texts:
            # No source content to verify against
            return "Information not found in the university knowledge base.", []

        # Check each sentence in the answer
        grounded_sentences = []
        used_source_indices: Set[int] = set()

        for sent in sentences:
            sent = sent.strip()
            if not sent:
                continue

            # Check if this sentence is grounded in any source
            is_grounded, best_match_idx = self._is_sentence_grounded(
                sent, source_texts, source_map
            )

            if is_grounded:
                grounded_sentences.append(sent)
                # Add ALL sources that match this sentence, not just the single best match.
                # This correctly reflects that a sentence can be grounded in multiple sources.
                if best_match_idx is not None:
                    threshold = self.similarity_threshold
                    for i, src_sent in enumerate(source_texts):
                        sim = self._calculate_similarity(sent, src_sent)
                        if sim >= threshold:
                            used_source_indices.add(source_map[i]["index"])
                    # Fallback: if no source reached threshold via the bulk scan
                    # (should not happen since _is_sentence_grounded already found one),
                    # add the best match anyway.
                    if not used_source_indices and best_match_idx is not None:
                        used_source_indices.add(source_map[best_match_idx]["index"])
            else:
                # Try to see if it's a combination or summary of multiple sources
                if self._is_summary_of_sources(sent, source_texts):
                    grounded_sentences.append(sent)
                    # Mark ALL sources that plausibly support this summary sentence
                    added_any = False
                    sent_words = set(re.findall(r'\b\w{4,}\b', sent.lower()))
                    for i, src in enumerate(sources):
                        content = src.get("content", "").lower()
                        src_words = set(re.findall(r'\b\w{4,}\b', content))
                        if sent_words and src_words:
                            overlap = len(sent_words & src_words)
                            coverage = overlap / len(sent_words)
                            if coverage >= 0.7:
                                used_source_indices.add(i)
                                added_any = True
                    if not added_any:
                        for i in range(min(2, len(source_map))):
                            used_source_indices.add(source_map[i]["index"])

        # Reconstruct the answer
        if not grounded_sentences:
            grounded_answer = "Information not found in the university knowledge base."
            used_sources = []
        else:
            grounded_answer = " ".join(grounded_sentences)
            used_sources = [sources[i] for i in sorted(used_source_indices)]

        # Post-process: ensure answer ends with proper punctuation
        if grounded_answer and not grounded_answer.endswith(('.', '!', '?')):
            grounded_answer += '.'

        return grounded_answer, used_sources

    def _split_into_sentences(self, text: str) -> List[str]:
        """
        Split text into sentences using NLTK.

        Args:
            text: Input text

        Returns:
            List of sentences
        """
        text = re.sub(r'\s+', ' ', text)
        try:
            sentences = sent_tokenize(text)
        except Exception:
            sentences = re.split(r'(?<=[.!?])\s+', text)
        return [s.strip() for s in sentences if s.strip()]

    def _is_sentence_grounded(
        self,
        sentence: str,
        source_texts: List[str],
        source_map: List[Dict[str, Any]]
    ) -> tuple[bool, Optional[int]]:
        """
        Check if a sentence is grounded in any source text.

        Args:
            sentence: Sentence to check
            source_texts: List of source sentences
            source_map: Mapping from source index to metadata

        Returns:
            Tuple of (is_grounded, best_matching_source_index)
        """
        best_similarity = 0.0
        best_index = None

        for i, source_sent in enumerate(source_texts):
            similarity = self._calculate_similarity(sentence, source_sent)
            if similarity > best_similarity:
                best_similarity = similarity
                best_index = i

        is_grounded = best_similarity >= self.similarity_threshold

        # Fallback: word-level overlap when SequenceMatcher is too strict
        # (handles paraphrased / rephrased sentences that reuse key terms)
        if not is_grounded:
            sent_words = set(re.findall(r'\b\w{4,}\b', sentence.lower()))
            if sent_words:
                for i, source_sent in enumerate(source_texts):
                    src_words = set(re.findall(r'\b\w{4,}\b', source_sent.lower()))
                    if src_words:
                        overlap = len(sent_words & src_words)
                        coverage = overlap / len(sent_words)
                        if coverage >= 0.5:
                            is_grounded = True
                            best_index = i
                            break

        return is_grounded, best_index if is_grounded else None

    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """
        Calculate similarity between two texts.

        Args:
            text1: First text
            text2: Second text

        Returns:
            Similarity score between 0 and 1
        """
        # Use SequenceMatcher for simplicity
        # In production, consider using embeddings or more sophisticated metrics
        return SequenceMatcher(None, text1.lower(), text2.lower()).ratio()

    def _is_summary_of_sources(
        self,
        sentence: str,
        source_texts: List[str],
    ) -> bool:
        """
        Check if a sentence might be a reasonable summary of multiple sources.

        Args:
            sentence: Sentence to check
            source_texts: List of source sentences

        Returns:
            True if the sentence appears to be a valid summary
        """
        sentence_words = set(re.findall(r'\b\w{4,}\b', sentence.lower()))

        if not sentence_words:
            return False

        # Check what percentage of meaningful words appear in sources
        matches = 0
        for word in sentence_words:
            for source_text in source_texts:
                if word in source_text.lower():
                    matches += 1
                    break  # Found in at least one source

        # Require at least 70% of meaningful words (stricter than before)
        coverage = matches / len(sentence_words) if sentence_words else 0
        return coverage >= 0.7

    def _best_source_for_summary(
        self,
        sentence: str,
        sources: List[Dict[str, Any]]
    ) -> Optional[int]:
        """Find the source index with the highest word overlap for a summary sentence."""
        words = set(re.findall(r'\b\w{4,}\b', sentence.lower()))
        if not words:
            return None
        best_score = 0
        best_idx = None
        for i, src in enumerate(sources):
            content = src.get("content", "").lower()
            src_words = set(re.findall(r'\b\w{4,}\b', content))
            overlap = len(words & src_words)
            if overlap > best_score:
                best_score = overlap
                best_idx = i
        return best_idx

    def extract_citations(
        self,
        answer: str,
        sources: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Extract which sources were cited in the answer with enriched metadata.

        Returns enriched citation dicts with:
        - All original source metadata
        - chunk_id: the chunk identifier
        - content_snippet: the most relevant sentence(s) from the source
        - relevance_score: overlap-based relevance score (0-1)

        Args:
            answer: Generated answer text
            sources: Source documents

        Returns:
            List of enriched citation dicts
        """
        cited_sources = []

        # Look for [Source X] patterns in the answer
        source_pattern = r'\[Source\s+(\d+)\]'
        matches = re.findall(source_pattern, answer)

        cited_indices = set()
        for match in matches:
            try:
                index = int(match) - 1  # Convert to 0-based index
                if 0 <= index < len(sources):
                    cited_indices.add(index)
            except ValueError:
                continue

        # Also check for implicit citations through content similarity
        if not cited_indices:
            answer_lower = answer.lower()
            words_in_answer = set(re.findall(r'\b\w{4,}\b', answer_lower))
            for i, source in enumerate(sources):
                content = source.get("content", "").lower()
                if not content or not words_in_answer:
                    continue
                words_in_source = set(re.findall(r'\b\w{4,}\b', content))
                overlap = len(words_in_answer & words_in_source)
                coverage = overlap / len(words_in_answer) if words_in_answer else 0
                if coverage > 0.35:
                    cited_indices.add(i)

        # Enrich citations with content_snippet, relevance_score, chunk_id
        for index in sorted(cited_indices):
            source = sources[index]
            content = source.get("content", "")
            answer_lower = answer.lower()
            words_in_answer = set(re.findall(r'\b\w{4,}\b', answer_lower))

            # Calculate relevance score
            relevance_score = 0.0
            if content and words_in_answer:
                words_in_source = set(re.findall(r'\b\w{4,}\b', content.lower()))
                if words_in_source:
                    overlap = len(words_in_answer & words_in_source)
                    relevance_score = min(overlap / max(len(words_in_answer), 1), 1.0)

            # Extract content snippet: find the most relevant sentence(s)
            content_snippet = None
            if content:
                source_sentences = self._split_into_sentences(content)
                best_sent = None
                best_overlap = 0
                for sent in source_sentences:
                    sent_words = set(re.findall(r'\b\w{4,}\b', sent.lower()))
                    overlap = len(words_in_answer & sent_words)
                    if overlap > best_overlap:
                        best_overlap = overlap
                        best_sent = sent
                if best_sent:
                    content_snippet = best_sent[:300]  # Truncate to 300 chars

            # Build enriched citation
            citation = dict(source)
            citation["chunk_id"] = source.get("chunk_id", source.get("document_id", None))
            citation["content_snippet"] = content_snippet
            citation["relevance_score"] = round(relevance_score, 4)
            cited_sources.append(citation)

        return cited_sources
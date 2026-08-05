"""Deterministic readability / simplification / meaning-preservation proxies.

Used by the simplification (brief §8), explain-this-rule (§7), and multilingual
(§9) evaluations. No LLM judge (that would break determinism and provider
independence, ADR-011 D4): reading difficulty is a length-based index, meaning
preservation is content-token overlap, and numeric accuracy reuses the grounding
number extractor.
"""

from __future__ import annotations

from app.chunking.text import split_sentences
from app.generation.grounding import content_tokens, numbers


def reading_difficulty(text: str) -> float:
    """A simple length-based difficulty index (higher = harder). Deterministic:
    mean words-per-sentence + mean characters-per-word."""
    sentences = split_sentences(text) or [text]
    words = text.split()
    if not words:
        return 0.0
    words_per_sentence = len(words) / len(sentences)
    chars_per_word = sum(len(w) for w in words) / len(words)
    return round(words_per_sentence + chars_per_word, 3)


def numbers_preserved(original: str, rewritten: str) -> bool:
    """Every number/date in the rewrite must appear in the original (§6, §8)."""
    return numbers(rewritten) <= numbers(original)


def meaning_preservation(original: str, rewritten: str) -> float:
    """Content-token overlap of the rewrite with the original (0..1)."""
    orig, new = content_tokens(original), content_tokens(rewritten)
    if not new:
        return 1.0 if not orig else 0.0
    return len(orig & new) / len(new)

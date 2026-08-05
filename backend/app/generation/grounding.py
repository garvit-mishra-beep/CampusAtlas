"""Per-sentence grounding validation (brief §10) — pure, no second LLM.

For each sentence of a candidate answer we ask: is this claim supported by the
evidence? Three deterministic, language-robust signals:

1. **Numeric consistency** — every number/date/percentage in the sentence must
   appear somewhere in the evidence. A fabricated figure (an invented deadline,
   percentage, eligibility) is the exact PRD §3.6 failure and is a hard
   UNSUPPORTED. This works in any language (digits are language-neutral).
2. **Citation coverage** — a sentence carrying a valid `[n]` marker is anchored
   to a real evidence block.
3. **Lexical overlap** (English only) — the fraction of content words shared with
   the evidence; the prompt forces near-verbatim (PRD §4.2), so grounded English
   sentences overlap heavily.

A response passes iff it contains no UNSUPPORTED sentence (rule #3). The fixed
refusal string is grounded by definition. Semantic entailment (NLI) is a Phase 9
concern (ADR-010 D1).
"""

from __future__ import annotations

import re

from app.chunking.text import split_sentences
from app.context.types import ContextPackage
from app.generation.constants import NOT_FOUND_RESPONSE
from app.generation.types import (
    GroundingReport,
    GroundingStatus,
    Language,
    SentenceGrounding,
)

_MARKER_RE = re.compile(r"\[(\d+)\]")
_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?%?")
# Unicode letter runs (no digits/underscore), so non-Latin scripts (Hindi) are
# tokenized too — numbers are handled separately by `_NUMBER_RE`.
_WORD_RE = re.compile(r"[^\W\d_]+")
_LOW_OVERLAP = 0.3

_STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "have",
        "in",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "to",
        "was",
        "with",
        "will",
        "shall",
        "must",
        "may",
        "not",
        "you",
        "your",
        "this",
        "these",
        "those",
        "which",
        "who",
        "whom",
        "whose",
        "if",
        "then",
        "than",
        "can",
        "could",
        "would",
        "should",
        "do",
        "does",
        "did",
        "but",
        "so",
        "such",
        "into",
        "over",
        "under",
        "within",
        "per",
    ]
)


def markers(text: str) -> list[int]:
    return [int(m) for m in _MARKER_RE.findall(text)]


def _strip_markers(text: str) -> str:
    return _MARKER_RE.sub("", text)


def numbers(text: str) -> set[str]:
    return {m.replace(",", "") for m in _NUMBER_RE.findall(text)}


def content_tokens(text: str) -> set[str]:
    return {t for t in _WORD_RE.findall(text.lower()) if len(t) > 1 and t not in _STOPWORDS}


def _ground_sentence(
    sentence: str,
    *,
    evidence_tokens: set[str],
    evidence_numbers: set[str],
    block_count: int,
    language: Language,
    threshold: float,
) -> SentenceGrounding:
    cited = [n for n in markers(sentence) if 1 <= n <= block_count]
    stripped = _strip_markers(sentence)
    toks = content_tokens(stripped)
    nums = numbers(stripped)

    if not toks and not nums:
        return SentenceGrounding(
            sentence, GroundingStatus.GROUNDED, 1.0, cited, "no factual content"
        )

    fabricated = nums - evidence_numbers
    if fabricated:
        return SentenceGrounding(
            sentence,
            GroundingStatus.UNSUPPORTED,
            0.0,
            cited,
            f"figure(s) not in evidence: {', '.join(sorted(fabricated))}",
        )

    overlap = (len(toks & evidence_tokens) / len(toks)) if toks else 1.0

    if language is not Language.EN:
        # Cross-lingual: lexical overlap is meaningless; rely on citations + numbers.
        if cited:
            return SentenceGrounding(sentence, GroundingStatus.GROUNDED, overlap, cited, "cited")
        return SentenceGrounding(
            sentence, GroundingStatus.AMBIGUOUS, overlap, cited, "uncited non-English claim"
        )

    if overlap >= threshold or cited:
        return SentenceGrounding(sentence, GroundingStatus.GROUNDED, overlap, cited, "supported")
    if overlap >= _LOW_OVERLAP:
        return SentenceGrounding(
            sentence, GroundingStatus.AMBIGUOUS, overlap, cited, "partial overlap"
        )
    return SentenceGrounding(
        sentence, GroundingStatus.UNSUPPORTED, overlap, cited, "no citation and low overlap"
    )


def ground_response(
    text: str, package: ContextPackage, *, language: Language, threshold: float
) -> GroundingReport:
    if text.strip() == NOT_FOUND_RESPONSE:
        return GroundingReport(sentences=[], grounding_score=1.0)

    evidence_text = " ".join(b.text for b in package.blocks)
    evidence_tokens = content_tokens(evidence_text)
    evidence_numbers = numbers(evidence_text)
    block_count = len(package.blocks)

    sentences = [
        _ground_sentence(
            sentence,
            evidence_tokens=evidence_tokens,
            evidence_numbers=evidence_numbers,
            block_count=block_count,
            language=language,
            threshold=threshold,
        )
        for sentence in split_sentences(text)
    ]
    factual = [s for s in sentences if s.reason != "no factual content"]
    grounded = sum(1 for s in factual if s.status is GroundingStatus.GROUNDED)
    score = (grounded / len(factual)) if factual else 1.0
    return GroundingReport(sentences=sentences, grounding_score=score)

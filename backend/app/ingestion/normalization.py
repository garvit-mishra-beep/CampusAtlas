"""Text normalization (brief §13) — pure, meaning-preserving string cleanup.

Applied to every text field of a `NormalizedDocument` after parsing. The golden
rule (brief §13): *normalize form, never meaning*. We fix encoding artifacts,
invisible characters, whitespace noise, line-break hyphenation, and stray bullet
glyphs — but we never paraphrase, translate, or drop real words. This matters
because PRD §4.2 requires near-verbatim reporting: if normalization altered the
text, every downstream quote would drift from the source.
"""

from __future__ import annotations

import re
import unicodedata

# Zero-width and BOM characters that carry no meaning but corrupt tokenization.
_INVISIBLE_CHARS = {
    "​",  # zero-width space
    "‌",  # zero-width non-joiner
    "‍",  # zero-width joiner
    "⁠",  # word joiner
    "﻿",  # BOM / zero-width no-break space
    "­",  # soft hyphen
}

# Common bullet glyphs that appear as leading list markers (brief §13). Stripped
# only from the START of list-item text — a bullet mid-sentence is real content.
_BULLET_CHARS = "•●○◦▪▫‣·∙*"
_LEADING_BULLET_RE = re.compile(rf"^[\s{re.escape(_BULLET_CHARS)}]+")

# Line-break hyphenation: "inter-\nnational" → "international". Conservative —
# only a letter, hyphen, newline, lowercase letter (an all-caps or digit
# following is more likely a real compound than a wrapped word).
_HYPHEN_LINEBREAK_RE = re.compile(r"([^\W\d_])-\n([a-z])")

_MULTISPACE_RE = re.compile(r"[^\S\n]+")  # runs of horizontal whitespace
_MULTINEWLINE_RE = re.compile(r"\n{3,}")


def _strip_invisibles(text: str) -> str:
    out = []
    for ch in text:
        if ch in _INVISIBLE_CHARS:
            continue
        # Drop control characters (category Cc) except tab/newline; drop other
        # format characters (Cf) such as directional marks.
        category = unicodedata.category(ch)
        if category == "Cc" and ch not in ("\n", "\t"):
            continue
        if category == "Cf":
            continue
        out.append(ch)
    return "".join(out)


def _fix_encoding(text: str) -> str:
    """Repair the most common mojibake: UTF-8 bytes mis-decoded as Latin-1
    (e.g. 'â€™' for '’'). Applied only when such a signature is present, so
    clean text is never touched."""

    if "Ã" in text or "â€" in text:
        try:
            repaired = text.encode("latin-1").decode("utf-8")
            # Only accept the repair if it did not itself introduce replacement
            # characters — otherwise the original was genuinely Latin-1.
            if "�" not in repaired:
                return repaired
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return text


def normalize_block(text: str) -> str:
    """Normalize a block of body text (paragraphs, cells, footnotes).

    De-hyphenates wrapped words, then flattens internal line breaks to single
    spaces — a paragraph is one logical run of text, and hard wraps are a
    rendering artifact, not meaning.
    """

    if not text:
        return ""
    text = _fix_encoding(text)
    text = unicodedata.normalize("NFC", text)
    text = _strip_invisibles(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _HYPHEN_LINEBREAK_RE.sub(r"\1\2", text)
    text = text.replace("\n", " ")
    text = _MULTISPACE_RE.sub(" ", text)
    return text.strip()


def normalize_multiline(text: str) -> str:
    """Normalize text where line breaks are meaningful (rare — kept for
    completeness). Collapses runs of spaces and 3+ blank lines, but preserves
    single newlines."""

    if not text:
        return ""
    text = _fix_encoding(text)
    text = unicodedata.normalize("NFC", text)
    text = _strip_invisibles(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [_MULTISPACE_RE.sub(" ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = _MULTINEWLINE_RE.sub("\n\n", text)
    return text.strip()


def normalize_list_item(text: str) -> str:
    """Normalize a list-item label: strip the leading bullet glyph (brief §13)
    then apply block normalization."""

    return normalize_block(_LEADING_BULLET_RE.sub("", text))

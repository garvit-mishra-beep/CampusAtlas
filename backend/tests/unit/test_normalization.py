"""Text-normalization tests (brief §13) — form only, never meaning.

Non-ASCII inputs/outputs are built with chr(0x....) so the source stays pure
ASCII and cannot be altered by any file-encoding round-trip.
"""

from __future__ import annotations

from app.ingestion.normalization import (
    normalize_block,
    normalize_list_item,
    normalize_multiline,
)

ZERO_WIDTH_SPACE = chr(0x200B)
SOFT_HYPHEN = chr(0x00AD)
BOM = chr(0xFEFF)
BULLET = chr(0x2022)
BLACK_CIRCLE = chr(0x25CF)
COMBINING_ACUTE = chr(0x0301)
E_ACUTE = chr(0x00E9)


def test_collapses_repeated_whitespace() -> None:
    assert normalize_block("a    b\t\tc") == "a b c"


def test_flattens_internal_linebreaks() -> None:
    assert normalize_block("line one\nline two") == "line one line two"


def test_dehyphenates_wrapped_words() -> None:
    assert normalize_block("inter-\nnational") == "international"


def test_does_not_join_legit_hyphenated_words() -> None:
    # Hyphen not at a line break must be preserved (meaning-preserving).
    assert normalize_block("well-known rule") == "well-known rule"


def test_strips_invisible_characters() -> None:
    dirty = f"75{ZERO_WIDTH_SPACE}% atten{SOFT_HYPHEN}dance{BOM}"
    assert normalize_block(dirty) == "75% attendance"


def test_unicode_nfc_normalization() -> None:
    # "e" + combining acute (U+0301) normalizes to precomposed U+00E9.
    assert normalize_block(f"{'e'}{COMBINING_ACUTE}cole") == f"{E_ACUTE}cole"


def test_repairs_common_mojibake() -> None:
    # "café" (U+00E9) encoded UTF-8 (0xC3 0xA9) then mis-decoded as Latin-1
    # yields "cafÃ©"; _fix_encoding restores it.
    mojibake = b"caf\xc3\xa9".decode("latin-1")
    assert normalize_block(mojibake) == f"caf{E_ACUTE}"


def test_leaves_clean_text_untouched() -> None:
    clean = "Students must maintain 75% attendance."
    assert normalize_block(clean) == clean


def test_strips_leading_bullet_glyphs() -> None:
    assert normalize_list_item(f"{BULLET} First point") == "First point"
    assert normalize_list_item(f"{BLACK_CIRCLE}   Second") == "Second"


def test_normalize_multiline_preserves_single_newlines() -> None:
    assert normalize_multiline("a\n\n\n\nb   c") == "a\n\nb c"


def test_empty_strings() -> None:
    assert normalize_block("") == ""
    assert normalize_list_item(BULLET) == ""

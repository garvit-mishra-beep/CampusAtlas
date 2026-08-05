"""Parser factory tests (brief §1)."""

from __future__ import annotations

import pytest
from app.core.config import get_settings
from app.ingestion.factory import create_parser

from tests.conftest import DOCLING_CORE_AVAILABLE


def test_unknown_backend_raises() -> None:
    settings = get_settings().model_copy(deep=True)
    settings.ingestion.parser_backend = "totally-unknown"
    with pytest.raises(ValueError, match="Unknown parser backend"):
        create_parser(settings)


@pytest.mark.skipif(not DOCLING_CORE_AVAILABLE, reason="docling_core not installed")
def test_docling_backend_builds_docling_parser() -> None:
    from app.ingestion.docling_parser import DoclingParser

    parser = create_parser(get_settings())
    assert isinstance(parser, DoclingParser)
    assert parser.name == "docling"

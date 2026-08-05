"""ParseDocumentService — runs the configured parser under a time budget.

A thin, parser-agnostic wrapper (business logic depends on the `DocumentParser`
interface, never Docling — brief §1). Its one job beyond delegation is enforcing
the parse timeout (brief §16), translating a blown budget into a typed,
retryable `ParseTimeoutError`.
"""

from __future__ import annotations

import asyncio

from app.ingestion.errors import ParseTimeoutError
from app.ingestion.normalized import NormalizedDocument
from app.ingestion.parser import DocumentParser, ParseSource


class ParseDocumentService:
    def __init__(self, parser: DocumentParser) -> None:
        self._parser = parser

    async def parse(self, source: ParseSource, *, timeout_seconds: int) -> NormalizedDocument:
        try:
            return await asyncio.wait_for(self._parser.parse(source), timeout=timeout_seconds)
        except TimeoutError as exc:
            raise ParseTimeoutError(
                f"Parsing exceeded the {timeout_seconds}s time budget."
            ) from exc

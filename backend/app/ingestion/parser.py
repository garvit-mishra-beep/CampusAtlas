"""The parser abstraction — business logic depends on THIS, never on Docling.

`DocumentParser` is the seam the prompt's "one improvement" is built around:

    Raw File → DocumentParser (interface) → NormalizedDocument → Chunking → …

The only concrete implementation this phase ships is `DoclingParser`
(app.ingestion.docling_parser), but the ingestion service, worker, and every
downstream stage are typed against this interface, so swapping parsers is an
adapter change and nothing else.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum

from app.ingestion.normalized import NormalizedDocument


class OcrMode(StrEnum):
    """OCR policy for a parse (brief §11 — OCR only when necessary)."""

    OFF = "off"  # never OCR
    AUTO = "auto"  # OCR only if the page has no extractable text layer
    FORCE = "force"  # always OCR (diagnostic / re-processing)


@dataclass(frozen=True, slots=True)
class ParseSource:
    """Everything a parser needs about the file it is about to read.

    Bytes are passed in memory (the worker has already downloaded them) rather
    than a path, so the parser has no coupling to how/where the file is stored.
    """

    content: bytes
    filename: str
    mime_type: str
    extension: str  # lowercase, includes the dot, e.g. ".pdf"


class DocumentParser(ABC):
    """Turns a raw file into a `NormalizedDocument`. Stateless and replaceable."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Stable parser identifier, persisted for provenance (e.g. "docling")."""

    @property
    @abstractmethod
    def version(self) -> str:
        """Parser/library version, persisted for provenance & reproducibility."""

    @abstractmethod
    async def parse(self, source: ParseSource) -> NormalizedDocument:
        """Parse `source` into a `NormalizedDocument`.

        Raises `app.ingestion.errors.IngestionError` subclasses on failure
        (encrypted, corrupted, empty, OCR failure, …) — never a bare library
        exception, so callers can classify transient vs permanent uniformly.
        """

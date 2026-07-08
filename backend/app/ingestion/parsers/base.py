"""Base parser interface."""

import abc
from typing import Dict, Any, Optional


class ParsedDocument:
    """Represents a parsed document."""

    def __init__(self, content: str, metadata: Optional[Dict[str, Any]] = None):
        self.content = content
        self.metadata = metadata or {}


class BaseParser(abc.ABC):
    """Abstract base class for document parsers."""

    @abc.abstractmethod
    async def parse(self, file_path: str) -> ParsedDocument:
        """Parse a file and return its text content and metadata."""
        raise NotImplementedError
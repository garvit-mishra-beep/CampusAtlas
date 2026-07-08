"""DOCX parser using unstructured."""

import logging
from typing import Dict, Any

from unstructured.partition.docx import partition_docx

from .base import BaseParser, ParsedDocument

logger = logging.getLogger(__name__)


class DOCXParser(BaseParser):
    """Parse DOCX files."""

    async def parse(self, file_path: str) -> ParsedDocument:
        """Parse DOCX and return text content."""
        try:
            elements = partition_docx(filename=file_path)
            text_parts = [str(el) for el in elements if str(el).strip()]
            full_text = "\n\n".join(text_parts)

            metadata = {
                "file_type": "docx",
                "element_count": len(elements),
            }

            logger.info(f"Parsed DOCX {file_path}: {len(full_text)} characters")
            return ParsedDocument(content=full_text, metadata=metadata)
        except Exception as e:
            logger.error(f"Failed to parse DOCX {file_path}: {e}")
            raise
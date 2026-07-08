"""PDF parser using unstructured."""

import logging
from typing import Dict, Any

from unstructured.partition.pdf import partition_pdf

from .base import BaseParser, ParsedDocument

logger = logging.getLogger(__name__)


class PDFParser(BaseParser):
    """Parse PDF files."""

    async def parse(self, file_path: str) -> ParsedDocument:
        """Parse PDF and return text content."""
        try:
            # Use unstructured to partition PDF
            elements = partition_pdf(filename=file_path)
            # Join text from all elements
            text_parts = [str(el) for el in elements if str(el).strip()]
            full_text = "\n\n".join(text_parts)

            # Basic metadata
            metadata = {
                "file_type": "pdf",
                "page_count": len(
                    [el for el in elements if getattr(el, "category", "") == "Page"]
                ),
                "element_count": len(elements),
            }

            logger.info(f"Parsed PDF {file_path}: {len(full_text)} characters")
            return ParsedDocument(content=full_text, metadata=metadata)
        except Exception as e:
            logger.error(f"Failed to parse PDF {file_path}: {e}")
            raise
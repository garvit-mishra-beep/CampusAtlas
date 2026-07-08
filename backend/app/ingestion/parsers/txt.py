"""TXT parser."""

import logging
from typing import Dict, Any

from .base import BaseParser, ParsedDocument

logger = logging.getLogger(__name__)


class TXTParser(BaseParser):
    """Parse plain text files."""

    async def parse(self, file_path: str) -> ParsedDocument:
        """Parse TXT file and return content."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

            metadata = {
                "file_type": "txt",
                "size_bytes": len(content.encode("utf-8")),
            }

            logger.info(f"Parsed TXT {file_path}: {len(content)} characters")
            return ParsedDocument(content=content, metadata=metadata)
        except UnicodeDecodeError:
            # Fallback to latin-1
            try:
                with open(file_path, "r", encoding="latin-1") as f:
                    content = f.read()
                metadata = {
                    "file_type": "txt",
                    "encoding": "latin-1",
                    "size_bytes": len(content.encode("latin-1")),
                }
                logger.info(
                    f"Parsed TXT {file_path} (latin-1): {len(content)} characters"
                )
                return ParsedDocument(content=content, metadata=metadata)
            except Exception as e:
                logger.error(f"Failed to parse TXT {file_path}: {e}")
                raise
        except Exception as e:
            logger.error(f"Failed to parse TXT {file_path}: {e}")
            raise
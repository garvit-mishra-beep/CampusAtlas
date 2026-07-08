"""Chunk data models."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class Chunk:
    """Represents a document chunk."""

    chunk_id: str
    document_id: str
    document_name: str
    page_number: int
    section_heading: Optional[str]
    chunk_type: str  # e.g., "text", "table", "list"
    tier_level: int
    department: str
    content: str
    token_count: int  # approximate token count
"""Data models for ingestion workflow."""

from dataclasses import dataclass, field
from typing import List, Optional
from app.models.document import DocumentStatus


@dataclass
class ProcessingState:
    """State passed between workflow activities."""

    document_id: str
    filename: str
    storage_path: str
    checksum: str
    department: Optional[str] = None
    tier_level: Optional[int] = None
    uploaded_by: Optional[str] = None

    # Processing results
    parsed_text: Optional[str] = None
    metadata: dict = field(default_factory=dict)
    chunks: List[dict] = field(default_factory=list)
    embeddings: List[List[float]] = field(default_factory=list)
    status: DocumentStatus = DocumentStatus.UPLOADED

    error: Optional[str] = None
"""Pydantic schemas for the admin API."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    document_id: str
    status: str
    job_id: Optional[str] = None


class IngestionStatusResponse(BaseModel):
    document_id: str
    document_name: str
    status: str
    progress_message: Optional[str] = None
    error_message: Optional[str] = None
    chunk_count: Optional[int] = None
    indexed_at: Optional[datetime] = None
    department: Optional[str] = None
    tier_level: Optional[int] = None
    file_size: Optional[int] = None


class DocumentListItem(BaseModel):
    document_id: str
    document_name: str
    tier_level: Optional[int] = None
    department: Optional[str] = None
    status: str
    chunk_count: Optional[int] = None
    file_size: Optional[int] = None
    uploaded_at: Optional[datetime] = None
    indexed_at: Optional[datetime] = None


class DocumentListResponse(BaseModel):
    items: list[DocumentListItem]
    total: int
    page: int
    page_size: int


class CorpusStatsResponse(BaseModel):
    total_documents: int
    by_tier: dict[str, int] = Field(default_factory=dict)
    by_department: dict[str, int] = Field(default_factory=dict)
    by_status: dict[str, int] = Field(default_factory=dict)
    total_chunks: int
    last_ingestion: Optional[datetime] = None
    failed_count: int

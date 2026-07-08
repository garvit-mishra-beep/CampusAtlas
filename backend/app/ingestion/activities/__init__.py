"""Activities for document ingestion workflow.

These run inside the Temporal worker. They use an async DB session to
update document status. The workflow itself is responsible for generating
the document_id and for retry semantics; the activities just execute.
"""

import hashlib
import logging
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import update
from temporalio import activity

from app.core.config import settings
from app.core.metrics import (
    documents_indexed_total,
    documents_failed_total,
    chunks_indexed_total,
)
from app.db import models
from app.db.session import AsyncSessionLocal
from app.ingestion.chunking import StructuralChunker
from app.ingestion.embeddings import SentenceTransformerEmbedding
from app.ingestion.parsers import factory as parser_factory
from app.storage import LocalStorage
from app.ingestion.vectorstore import QdrantVectorStore


logger = logging.getLogger(__name__)


# Lazy singleton holders
_storage: Optional[LocalStorage] = None
_chunker: Optional[StructuralChunker] = None
_embedder: Optional[SentenceTransformerEmbedding] = None
_vector_store: Optional[QdrantVectorStore] = None


def _get_storage() -> LocalStorage:
    global _storage
    if _storage is None:
        _storage = LocalStorage()
    return _storage


def _get_chunker() -> StructuralChunker:
    global _chunker
    if _chunker is None:
        _chunker = StructuralChunker()
    return _chunker


def _get_embedder() -> SentenceTransformerEmbedding:
    global _embedder
    if _embedder is None:
        _embedder = SentenceTransformerEmbedding()
    return _embedder


def _get_vector_store() -> QdrantVectorStore:
    global _vector_store
    if _vector_store is None:
        _vector_store = QdrantVectorStore()
    return _vector_store


# === Status helpers ===

async def _set_status(
    document_id: str,
    status: str,
    *,
    progress_message: Optional[str] = None,
    error_message: Optional[str] = None,
) -> None:
    values: dict = {"status": status}
    if progress_message is not None:
        values["progress_message"] = progress_message
    if error_message is not None:
        values["error_message"] = error_message
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(models.Document)
            .where(models.Document.id == uuid.UUID(document_id))
            .values(**values)
        )
        await session.commit()


@activity.defn
async def store_file_activity(
    document_id: str,
    file_data: bytes,
    filename: str,
    department: Optional[str] = None,
    tier_level: Optional[int] = None,
    uploaded_by: Optional[str] = None,
) -> dict:
    """Persist the uploaded file and return its storage path + checksum.

    The document row is created upstream in the admin upload endpoint; this
    activity only writes the file to storage. If the row doesn't exist, the
    document_id is still returned so subsequent activities can address it
    (and the workflow will fail loudly at the next status update).
    """
    try:
        sha256_hash = hashlib.sha256()
        sha256_hash.update(file_data)
        checksum = sha256_hash.hexdigest()

        # Write to the same location the admin endpoint used
        target_dir = Path("./storage/uploads")
        target_dir.mkdir(parents=True, exist_ok=True)
        storage_path = str(target_dir / f"{document_id}_{filename}")

        # Only write if missing — supports re-index of an existing file
        if not Path(storage_path).exists():
            Path(storage_path).write_bytes(file_data)

        return {
            "storage_path": storage_path,
            "checksum": checksum,
            "file_size": len(file_data),
            "department": department,
            "tier_level": tier_level,
            "uploaded_by": uploaded_by,
        }
    except Exception as exc:
        logger.exception("Failed to store file %s", filename)
        raise


@activity.defn
async def parse_document_activity(
    document_id: str,
    storage_path: str,
) -> dict:
    """Parse the stored file into text + metadata."""
    try:
        await _set_status(
            document_id, "processing", progress_message="Parsing document structure..."
        )
        file_stream = await _get_storage().get_file(storage_path)
        ext = Path(storage_path).suffix.lstrip(".")
        parser = parser_factory.get_parser(ext)
        parsed = await parser.parse(file_stream)
        file_stream.close()
        logger.info("Parsed %s: %d chars", storage_path, len(parsed.content))
        return {"text": parsed.content, "metadata": parsed.metadata}
    except Exception:
        logger.exception("Failed to parse %s", storage_path)
        raise


@activity.defn
async def chunk_document_activity(
    document_id: str,
    text: str,
    metadata: dict,
) -> List[dict]:
    """Split text into chunks."""
    try:
        await _set_status(
            document_id, "processing", progress_message="Chunking document..."
        )
        chunk_objs: List = await _get_chunker().chunk(
            text=text,
            document_id=document_id,
            document_name=metadata.get("filename", "unknown"),
            metadata=metadata,
        )
        chunks = [
            {
                "text": chunk.content,
                "metadata": {
                    "page_number": chunk.page_number,
                    "section_heading": chunk.section_heading,
                    "chunk_type": chunk.chunk_type,
                    "tier_level": chunk.tier_level,
                    "department": chunk.department,
                    "token_count": chunk.token_count,
                },
            }
            for chunk in chunk_objs
        ]
        logger.info("Created %d chunks for %s", len(chunks), document_id)
        return chunks
    except Exception:
        logger.exception("Failed to chunk %s", document_id)
        raise


@activity.defn
async def embed_chunks_activity(
    document_id: str,
    chunks: List[dict],
) -> List[List[float]]:
    """Generate embeddings for chunk texts."""
    try:
        await _set_status(
            document_id, "processing", progress_message="Generating embeddings..."
        )
        texts = [chunk["text"] for chunk in chunks]
        embeddings = await _get_embedder().embed_texts(texts)
        logger.info("Generated %d embeddings for %s", len(embeddings), document_id)
        return embeddings
    except Exception:
        logger.exception("Failed to embed %s", document_id)
        raise


@activity.defn
async def upsert_vectors_activity(
    document_id: str,
    filename: str,
    chunks: List[dict],
    embeddings: List[List[float]],
    department: Optional[str],
    tier_level: Optional[int],
) -> int:
    """Upsert chunk vectors into Qdrant. Returns the chunk count."""
    try:
        await _set_status(
            document_id, "processing", progress_message="Writing to vector index..."
        )
        payloads = []
        for idx, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
            payload = {
                "document_id": document_id,
                "document_name": filename,
                "chunk_index": idx,
                "text": chunk["text"],
                "page_number": chunk["metadata"].get("page_number", 1),
                "section_heading": chunk["metadata"].get("section_heading"),
                "chunk_type": chunk["metadata"].get("chunk_type", "text"),
                "tier_level": chunk["metadata"].get("tier_level", tier_level or 1),
                "department": chunk["metadata"].get("department", department or "Unknown"),
                "token_count": chunk["metadata"].get("token_count", 0),
            }
            payloads.append(payload)
        ids = [str(uuid.uuid4()) for _ in range(len(embeddings))]
        await _get_vector_store().upsert_vectors(
            vectors=embeddings,
            payloads=payloads,
            ids=ids,
        )
        logger.info("Upserted %d vectors for %s", len(embeddings), document_id)
        return len(embeddings)
    except Exception:
        logger.exception("Failed to upsert vectors for %s", document_id)
        raise


@activity.defn
async def mark_indexed_activity(
    document_id: str,
    chunk_count: int,
    embedding_model_version: str,
) -> None:
    """Mark the document as indexed and record the chunk count + model version."""
    try:
        from datetime import datetime
        async with AsyncSessionLocal() as session:
            await session.execute(
                update(models.Document)
                .where(models.Document.id == uuid.UUID(document_id))
                .values(
                    status=models.DocumentStatus.INDEXED,
                    chunk_count=chunk_count,
                    embedding_model_version=embedding_model_version,
                    indexed_at=datetime.utcnow(),
                    progress_message="Indexed",
                    error_message=None,
                )
            )
            await session.commit()
        documents_indexed_total.inc()
        chunks_indexed_total.inc(chunk_count)
    except Exception:
        logger.exception("Failed to mark %s indexed", document_id)
        raise


@activity.defn
async def mark_failed_activity(document_id: str, error_message: str) -> None:
    """Mark the document as failed with the given error message."""
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(
                update(models.Document)
                .where(models.Document.id == uuid.UUID(document_id))
                .values(
                    status=models.DocumentStatus.FAILED,
                    error_message=error_message,
                    progress_message="Failed",
                )
            )
            await session.commit()
        documents_failed_total.inc()
    except Exception:
        logger.exception("Failed to mark %s failed", document_id)
        # Do not re-raise — the workflow is already failing.

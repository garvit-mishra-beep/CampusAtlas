"""Ingest all .txt corpus documents into V2 corpus using section-aware chunking."""
import asyncio
import json
import logging
import shutil
import uuid
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, PointStruct, VectorParams

from app.ingestion.embeddings.sentence_transformer import SentenceTransformerEmbedding
from evaluation.corpus.section_aware_chunker import chunk_document, detect_department

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

CORPUS_DIR = Path(__file__).parent / "documents"
CHUNK_MAPPING_PATH = Path(__file__).parent / "chunk_mapping_v3.json"
QDRANT_STORAGE_PATH = Path(__file__).parent / "qdrant_storage_v3"

COLLECTION_NAME = "campusatlas_documents_v3"
VECTOR_SIZE = 1024


def read_corpus_files():
    files = []
    for fp in sorted(CORPUS_DIR.glob("*.txt")):
        text = fp.read_text(encoding="utf-8").strip()
        if not text:
            continue
        files.append({
            "document_id": str(uuid.uuid5(uuid.NAMESPACE_DNS, fp.stem)),
            "document_name": fp.name.replace(".txt", ".pdf"),
            "filename": fp.name,
            "text": text,
        })
    logger.info("Found %d corpus files", len(files))
    return files


async def main():
    embedder = SentenceTransformerEmbedding(model_name="BAAI/bge-large-en-v1.5")

    if QDRANT_STORAGE_PATH.exists():
        shutil.rmtree(QDRANT_STORAGE_PATH)
    client = QdrantClient(path=str(QDRANT_STORAGE_PATH))
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
    )
    logger.info("Created collection '%s'", COLLECTION_NAME)

    documents = read_corpus_files()
    all_chunks = []
    all_texts = []
    all_payloads = []

    for doc in documents:
        dept = detect_department(doc["filename"])
        metadata = {"page_number": 1, "tier_level": 1, "department": dept}
        chunks = chunk_document(
            text=doc["text"],
            document_id=doc["document_id"],
            document_name=doc["document_name"],
            metadata=metadata,
            target_words=250,
            max_words=350,
            min_words=80,
        )
        for c in chunks:
            payload = {
                "document_id": c.document_id,
                "document_name": c.document_name,
                "chunk_index": len(all_chunks),
                "text": c.content,
                "page_number": c.page_number,
                "section_heading": c.section_heading,
                "subsection": c.subsection,
                "topic": c.topic,
                "chunk_type": c.chunk_type,
                "tier_level": c.tier_level,
                "department": c.department,
                "token_count": c.token_count,
            }
            all_chunks.append(c)
            all_texts.append(c.content)
            all_payloads.append(payload)

    logger.info("Chunked into %d chunks", len(all_chunks))

    vectors = embedder.embed_texts(all_texts)
    logger.info("Generated %d embeddings", len(vectors))

    points = [
        PointStruct(id=idx, vector=vec, payload=pl)
        for idx, (vec, pl) in enumerate(zip(vectors, all_payloads))
    ]
    client.upsert(collection_name=COLLECTION_NAME, points=points, wait=True)
    logger.info("Upserted %d points", len(points))

    mapping = []
    for c, point in zip(all_chunks, points):
        mapping.append({
            "chunk_id": str(point.id),
            "document_name": c.document_name,
            "section_heading": c.section_heading,
            "topic": c.topic,
            "text": c.content,
        })
    CHUNK_MAPPING_PATH.write_text(json.dumps(mapping, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("Chunk mapping written to %s", CHUNK_MAPPING_PATH)

    count = client.count(collection_name=COLLECTION_NAME)
    logger.info("Qdrant collection '%s' contains %d points", COLLECTION_NAME, count.count)


if __name__ == "__main__":
    asyncio.run(main())

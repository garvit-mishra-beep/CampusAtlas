"""
Re-seed Qdrant with extended corpus (45 chunks, 44 documents).
Preserves existing chunk IDs (0-23) and appends new ones (24-44).
"""
import json
import logging
import shutil
import sys
import os
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
os.environ.setdefault("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/slm")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("QDRANT_URL", "http://localhost:6333")
os.environ.setdefault("TEMPORAL_HOST", "localhost:7233")
os.environ.setdefault("JWT_SECRET", "eval-session-secret-key-not-for-production")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, PointStruct, VectorParams
from app.ingestion.embeddings.sentence_transformer import SentenceTransformerEmbedding

COLLECTION_NAME = "campusatlas_documents"
VECTOR_SIZE = 1024
QDRANT_PATH = Path(__file__).parent.parent / "evaluation" / "corpus" / "qdrant_storage"
CHUNK_MAPPING = Path(__file__).parent.parent / "evaluation" / "corpus" / "chunk_mapping_extended.json"

def main():
    with open(CHUNK_MAPPING, 'r') as f:
        mapping = json.load(f)

    print(f"Loading {len(mapping)} chunks from extended mapping...")

    embedder = SentenceTransformerEmbedding(model_name="BAAI/bge-large-en-v1.5")

    if QDRANT_PATH.exists():
        shutil.rmtree(QDRANT_PATH)
        logger.info("Removed existing Qdrant storage")

    client = QdrantClient(path=str(QDRANT_PATH))
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
    )
    logger.info("Created collection '%s'", COLLECTION_NAME)

    texts = [c["text"] for c in mapping]
    vectors = embedder.embed_texts(texts)
    logger.info("Generated %d embeddings", len(vectors))

    points = []
    for c, vec in zip(mapping, vectors):
        chunk_id = int(c["chunk_id"])
        points.append(PointStruct(
            id=chunk_id,
            vector=vec,
            payload={
                "document_name": c["document_name"],
                "text": c["text"],
                "chunk_id": c["chunk_id"],
            }
        ))

    client.upsert(collection_name=COLLECTION_NAME, points=points, wait=True)
    logger.info("Upserted %d points", len(points))

    count = client.count(collection_name=COLLECTION_NAME)
    logger.info("Qdrant collection '%s' contains %d points", COLLECTION_NAME, count.count)

    print(f"\n=== QDRANT RE-SEEDED SUCCESSFULLY ===")
    print(f"Documents: 44")
    print(f"Chunks: {len(mapping)}")
    print(f"Storage: {QDRANT_PATH}")

if __name__ == "__main__":
    main()

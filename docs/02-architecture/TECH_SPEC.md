# Technical Specification

## 1. System Architecture Diagram

```
+-------------------------------------------------------------+
|                     Next.js 14 Frontend                     |
+-------------------------------------------------------------+
                              | HTTPS
                              v
+-------------------------------------------------------------+
|                FastAPI Backend (Async API)                  |
+-------------------------------------------------------------+
     |                    |                      |
     | PostgreSQL 16      | Redis                | Temporal.io Trigger
     v                    v                      v
+------------+       +-----------+       +--------------------+
| Relational |       | Caching & |       | Ingestion Workflow |
|    DB      |       |  Queues   |       |   (Temporal.io)    |
+------------+       +-----------+       +--------------------+
                                                 |
                                                 v
                                         +--------------------+
                                         | Ingestion Workers  |
                                         | (Marker/Unstruct)  |
                                         +--------------------+
                                                 |
                                                 v
                                         +--------------------+
                                         | Qdrant DB (Vector) |
                                         +--------------------+
```

## 2. Ingestion Pipeline Data Flow
1. **Upload**: User uploads a document (PDF, DOCX, TXT) via the Next.js frontend to FastAPI.
2. **Persistence**: FastAPI writes document metadata to PostgreSQL and uploads raw bytes to AWS S3.
3. **Temporal Trigger**: FastAPI triggers a Temporal workflow:
   - **Parse**: Marker (layout-aware parsing for PDFs) or Unstructured (for DOCX/TXT) extracts text, structures, and tables.
   - **Chunk**: Structural-semantic hybrid chunking creates chunks of 512 tokens (600 max) with 15% sentence-aligned overlap.
   - **Embed**: BAAI/bge-large-en-v1.5 embedding model encodes text chunks.
   - **Upsert**: Vectors and metadata payloads are upserted into Qdrant.

## 3. Query Pipeline Data Flow
1. **Query Input**: Student submits a query.
2. **Intent Classification**: Classifier verifies domain (Learning vs. Campus vs. Productivity).
3. **Retrieval**:
   - Qdrant queries dense vector space.
   - Sparse search queries index via BM25 payload filters.
   - Server-side Reciprocal Rank Fusion (RRF) merges results.
4. **Reranking**: BAAI/bge-reranker-v2-m3 scores and cuts context down to top 5 chunks.
5. **Generation**: Prompt and contexts are sent to vLLM (Qwen2.5-14B-Instruct) for streaming output.
6. **Hallucination Verification**: Concurrent sentence entailment checker runs against context. If a sentence fails entailment, it is blocked or corrected before output.

Database schemas are defined in [SCHEMA.md](../03-engineering/SCHEMA.md). Production prompt templates are defined in [PROMPTS.md](../03-engineering/PROMPTS.md).


## Related Documents
- [Database Schemas](../03-engineering/SCHEMA.md)
- [Active Model Registry](../03-engineering/MODEL_REGISTRY.md)
- [Pipeline Topologies](GRAPH_TOPOLOGY.md)

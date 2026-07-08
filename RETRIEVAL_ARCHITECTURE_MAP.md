# Retrieval Architecture Map

## Overview
This document maps the complete architecture of the CampusAtlas RAG system based on actual source code inspection.

## Core Architecture Layers

### 1. Infrastructure Layer
- **Database**: PostgreSQL 16 (document metadata storage)
- **Vector Database**: Qdrant (vector storage and similarity search)
- **Cache**: Redis (session & payload caching)
- **Orchestration**: Temporal.io (asynchronous document ingestion workflows)
- **Message Queue**: Implicit in Temporal workflow system

### 2. Backend Layer (FastAPI)
- **Framework**: FastAPI (async)
- **API Endpoints**:
  - `POST /documents/upload` - Document upload and ingestion initiation
  - `GET /documents/{document_id}` - Document status checking
  - `POST /query` - Main RAG query endpoint (non-streaming)
  - `POST /query/stream` - Streaming RAG query endpoint
- **Health Check**: `GET /health`

### 3. Core Services
- **Configuration**: Pydantic Settings (`app/core/config.py`)
- **Database Models**: SQLAlchemy ORM (`app/db/models.py`)
- **Storage Abstraction**: Local file storage (`app/storage/local.py`)
- **Document Parsing**: Multiple parsers (`app/ingestion/parsers/`)

### 4. Ingestion Pipeline (Temporal Workflow)
**Workflow**: `DocumentIngestionWorkflow` (`app/ingestion/workflows/document_ingestion.py`)
1. `store_file_activity` - Store uploaded file, compute checksum
2. `parse_document_activity` - Extract text and metadata using appropriate parser
3. `chunk_document_activity` - Split text into chunks using StructuralChunker
4. `embed_chunks_activity` - Generate embeddings using SentenceTransformer
5. `upsert_vectors_activity` - Store vectors and metadata in Qdrant
6. `update_status_activity` - Update document status in PostgreSQL

### 5. Retrieval System
**Hybrid Retriever**: `HybridRetriever` (`app/retrieval/hybrid/hybrid_retriever.py`)
- **Dense Retriever**: Sentence Transformers + Qdrant (`app/retrieval/dense/dense_retriever.py`)
- **Sparse Retriever**: BM25 over Qdrant payload (`app/retrieval/sparse/sparse_retriever.py`)
- **Fusion**: Reciprocal Rank Fusion (RRF) with k=60
- **Re-ranking**: Optional Cross-Encoder (BAAI/bge-reranker-v2-m3)

### 6. Generation Pipeline
**Generation Service**: `GenerationService` (`app/generation/service.py`)
- **LLM Provider**: LiteLLM abstraction supporting multiple providers
- **Primary Model**: Qwen2.5-14B-Instruct (per docs) / llama2 (per config fallback)
- **Entailment Check**: Llama-3.1-8B-Instruct (per docs)
- **Grounding Verifier**: Custom similarity-based verification (`app/generation/grounding.py`)
- **Prompt Builder**: Template-based prompt construction (`app/generation/prompt_builder.py`)
- **Citation Extraction**: Pattern matching + content similarity

### 7. Frontend Layer
- **Framework**: Next.js 15 App Router
- **Language**: TypeScript with React 19
- **Styling**: Tailwind CSS
- **UI Components**: Radix UI primitives
- **State Management**: Zustand

## Data Flow Maps

### Document Ingestion Flow
```
User Upload → FastAPI Upload Endpoint → Temporal Client → 
DocumentIngestionWorkflow → 
  [store_file] → [parse_document] → [chunk_document] → 
  [embed_chunks] → [upsert_vectors] → [update_status] → 
PostgreSQL (metadata) + Qdrant (vectors)
```

### Query Processing Flow
```
User Query → FastAPI Query Endpoint → 
  [query_classification] → 
  HybridRetriever.search() → 
    [DenseRetriever] + [SparseRetriever] → 
    [RRF Fusion] → [Optional Cross-Encoder Re-rank] → 
Top-K Results → 
GenerationService.generate_answer() → 
  [PromptBuilder] → 
  [LLM Completion] → 
  [GroundingVerifier] → 
  [Citation Extraction] → 
Response with Answer + Citations
```

### Hybrid Retrieval Details
```
Query → 
  Dense Path: Query Embedding → Qdrant Vector Search → Dense Scores
  Sparse Path: BM25 Scoring over Payload Text → Sparse Scores
  → RRF Fusion → Top-K Candidate Selection → 
  Payload Retrieval → Optional Cross-Encoder Re-ranking → 
Final Results
```

### Grounding Process
```
Generated Answer → Sentence Splitting → 
For each sentence:
  Compare vs Source Sentences (similarity threshold) → 
  Grounded Sentences → 
Reconstruct Answer + Citation Extraction
```

## Service Dependencies

### External Services
- **PostgreSQL**: Document metadata, workflow state
- **Qdrant**: Vector storage (dense + sparse), payload storage
- **Redis**: Caching layer (used in generation service for LiteLLM?)
- **Temporal**: Workflow orchestration for ingestion pipeline
- **LLM Provider**: vLLM/LiteLLM endpoint (Qwen2.5-14B-Instruct)

### Internal Dependencies
- Generation Service → Grounding Verifier → Prompt Builder
- Hybrid Retriever → Dense Retriever + Sparse Retriever
- Ingestion Activities → Parser Factory + Structural Chunker + Embedder + Vector Store
- API Layer → Temporal Client + Database Session + Config

## Configuration Points
- **Environment Variables**: `.env` file mapped to Settings class
- **Vector Size**: 1024 (BAAI/bge-large-en-v1.5)
- **Chunk Size**: 512 target, 600 max tokens (StructuralChunker)
- **Embedding Model**: BAAI/bge-large-en-v1.5 (SentenceTransformer)
- **Cross-Encoder**: BAAI/bge-reranker-v2-m3 (optional)
- **LLM**: Qwen2.5-14B-Instruct (primary), Llama-3.1-8B-Instruct (entailment)
- **RRF Parameter**: k=60
- **Grounding Threshold**: 0.7 (similarity threshold)
- **BM25 Parameters**: k1=1.5, b=0.75

## Security Boundaries
- File upload validation (extension, size)
- Temporal workflow isolation
- Database parameterized queries
- Qdrant parameterized queries
- LLM prompt isolation (no direct user input in model parameters)
- Grounding verification prevents hallucination

## Scalability Characteristics
- **Horizontal Scaling**: 
  - FastAPI: Stateless, can scale behind load balancer
  - Workers: Temporal workers can scale independently
  - Qdrant: Supports clustering/sharding
  - PostgreSQL: Read replicas, connection pooling
- **Vertical Scaling**:
  - Embedding/Generation: GPU acceleration possible
  - Qdrant: Memory-intensive for large vector sets
- **Bottlenecks**:
  - Temporal workflow serialization (single workflow per document)
  - Embedding generation (CPU/GPU bound)
  - LLM generation latency
  - Qdrant search latency (vector size dependent)

## Monitoring & Observability
- **Logging**: Standard Python logging throughout
- **Metrics**: Latency tracking in query endpoint (retrieval, generation, grounding)
- **Health Checks**: All infrastructure services have health checks
- **Tracing**: Potential for OpenTelemetry integration (not currently implemented)
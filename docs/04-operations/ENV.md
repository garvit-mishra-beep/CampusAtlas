# Environment Variables

This document defines the configuration schema for the SLM deployment.

## 1. Backend Core API Configuration
- `SLM_ENVIRONMENT`: Deployment tier (`development`, `staging`, `production`). Default: `development`.
- `SLM_SECRET_KEY`: Long random hex string used to sign JWT cookies. **Required**.
- `JWT_ALGORITHM`: Signature verification algorithm. Default: `HS256`.
- `DATABASE_URL`: PostgreSQL connection string. Example: `postgresql://postgres:postgres@db:5432/slm_db`. **Required**.
- `REDIS_URL`: Redis caching endpoint. Example: `redis://redis:6379/0`. **Required**.
- `CORS_ORIGINS`: JSON-serialized list of frontend origins allowed. Example: `["http://localhost:3000"]`.

## 2. Ingestion & Retrieval Services
- `QDRANT_HOST`: Hostname of the Qdrant vector database. Default: `qdrant`.
- `QDRANT_PORT`: Port of the Qdrant instance. Default: `6333`.
- `QDRANT_API_KEY`: Authentication key for Qdrant Cloud/Cluster. Optional in dev.
- `TEMPORAL_HOST`: Hostname of the Temporal orchestration engine. Default: `temporal`.
- `TEMPORAL_PORT`: Port of the Temporal server. Default: `7233`.

## 3. Model Server Integration
- `VLLM_API_URL`: Fully qualified endpoint of the vLLM container server. Example: `http://vllm-service:8000/v1`. **Required**.
- `RERANKER_ENDPOINT`: Inference URL for the Cross-Encoder model. Example: `http://reranker-service:8001/predict`. **Required**.
- `EMBEDDING_MODEL_PATH`: Directory containing the embedding checkpoint. Default: `BAAI/bge-large-en-v1.5`.

## 4. Monitoring & Alerting
- `SENTRY_DSN`: Error logging endpoint URL. Optional.
- `PROMETHEUS_METRICS_PORT`: Exporter port. Default: `9100`.

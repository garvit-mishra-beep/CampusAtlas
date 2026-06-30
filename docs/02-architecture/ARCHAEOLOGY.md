# Architecture Reassessment Log

Purpose:
Track architectural decisions that may need to be revisited in the future.

## Reassessment Log Entries

### 1. Qdrant vs pgvector
* **Topic**: Vector Database Selection
* **Current Decision**: Use standalone Qdrant instance for dense + sparse vector index payloads.
* **Rationale**: Native support for hybrid dense/sparse search, payload filtering at scale, and high-performance querying under parallel load.
* **Risks**: Increased infrastructure complexity due to managing both PostgreSQL and Qdrant database clusters.
* **Revisit Trigger**: Database management overhead increases disproportionately, or pgvector support for hybrid sparse-dense searching matches Qdrant capabilities.
* **Owner**: Database Architect / Backend Team
* **Status**: Active

### 2. Temporal vs simpler workflow orchestration
* **Topic**: Async Document Ingestion Pipeline Workflow Engine
* **Current Decision**: Orchestrate PDF parsing, text chunking, and vector indexing using Temporal.io.
* **Rationale**: Provides durability, step-level retries, checkpointing, and execution state histories for complex document ingestion workflows.
* **Risks**: Higher initial learning curve and infrastructure deployment cost compared to lightweight task queues (e.g., Celery or Redis).
* **Revisit Trigger**: Ingestion workflows remain structurally simple, or Temporal.io maintenance resource overhead exceeds engineering budgets.
* **Owner**: DevOps / Backend Team
* **Status**: Active

### 3. vLLM autoscaling strategy
* **Topic**: LLM Generation Inference Engine Serving
* **Current Decision**: Host Qwen2.5-14B-Instruct and Llama-3.1-8B-Instruct checkpoints on self-managed vLLM containers.
* **Rationale**: Out-of-the-box continuous batching, high throughput, and lower response latency budgets than hosted generic APIs.
* **Risks**: Idle GPU infrastructure costs during low-demand campus periods (e.g., university holidays).
* **Revisit Trigger**: Hosted serverless LLM provider APIs achieve compliance compatibility and offer lower operational cost models.
* **Owner**: DevOps / ML Engineer
* **Status**: Active

### 4. Semantic cache effectiveness
* **Topic**: Prompt Response Cache layer
* **Current Decision**: Utilize a Redis cache layer for exact-match prompt strings.
* **Rationale**: Immediate response times for common university questions (e.g., academic calendar dates).
* **Risks**: Potential retrieval cache drifts if official university handbooks update but the cache remains active.
* **Revisit Trigger**: Cache hit rates drop below 10%, or cache eviction logic complexity leads to outdated student answers.
* **Owner**: Backend Team
* **Status**: Proposed

### 5. Tier governance scalability
* **Topic**: Content Ingestion Verification Approval Tiers
* **Current Decision**: Enforce administrative physical sign-off rules for Tier 1 documents.
* **Rationale**: Guarantees source alignment to protect student learning machine integrity.
* **Risks**: Potential bottlenecking in administrative workflows during registration or syllabus updates.
* **Revisit Trigger**: Document approval queue delays exceed 72 hours under institutional loads.
* **Owner**: Lead Product Manager / Institutional Lead
* **Status**: Active

### 6. Multi-tenancy isolation strategy
* **Topic**: Departmental Tenant Data Scopes
* **Current Decision**: Logical isolation using Qdrant payload filters matching user metadata attributes.
* **Rationale**: Minimizes infrastructure overhead by sharing a single collection index while enforcing scopes.
* **Risks**: High risk of information leaks if search query metadata filtering parameters are bypassed or misconfigured.
* **Revisit Trigger**: FERPA audits mandate strict physical indices database separation, or tenant scale impacts indexing speed.
* **Owner**: Principal Architect / Security Team
* **Status**: Active

# Architecture Decision Records (ADRs)

## ADR 001: Choice of Qdrant for Hybrid Search & Payload Filtering
- **Context**: The product requires strict institutional governance checks. We must partition documents by departments and tiers in a single low-latency round-trip.
- **Decision**: Adopt Qdrant. It offers native dense vector search alongside payload filters (`tier_level`, `department`) and sparse search support.
- **Consequences**: Avoids complex cross-database joins and keeps latency < 100ms.

## ADR 002: vLLM serving Qwen2.5-14B-Instruct
- **Context**: Low latency (<5s end-to-end) and continuous batching are required under concurrent class loads.
- **Decision**: Serve Qwen2.5-14B-Instruct using vLLM, deploying autoscaling GPU nodes on Modal/Baseten.
- **Consequences**: Efficient memory usage (PagedAttention) and scale-to-zero capabilities.

## ADR 003: Native SDKs + LiteLLM over LangChain
- **Context**: LangChain introduces high abstraction overhead, causing latency drops and debug complexity.
- **Decision**: Use native SDKs for Qdrant and Temporal, combined with LiteLLM for routing queries to LLM backends.
- **Consequences**: Simplifies control paths and keeps memory footprints small.

## ADR 004: Temporal.io for Ingestion Orchestration
- **Context**: Document parsing (using Marker and OCR) is slow and prone to task worker timeouts.
- **Decision**: Deploy Temporal.io workflows to orchestrate parsing, chunking, and vector indexing.
- **Consequences**: Out-of-the-box support for retries, step timeouts, and persistent status tracking.

## ADR 005: Concurrent Sentence Entailment Checker
- **Context**: A full LLM second-pass audit of answers introduces 2.0s+ of latency, breaching the 5s target.
- **Decision**: Execute concurrent sentence-level entailment classification alongside stream generation.
- **Consequences**: Retains the streaming experience while offering strong hallucination prevention.

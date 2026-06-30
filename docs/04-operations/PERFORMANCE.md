# Latency Budgets & Performance Metrics

To achieve our target end-to-end response latency of **under 5.0 seconds** (p95), the pipeline allocates the following millisecond budgets:

| Stage | Budget (p95) | Cumulative | Lever if Regressed |
|---|---|---|---|
| **Intent Classify** | 200ms | 200ms | Fallback to simple regex router |
| **Qdrant Search** | 100ms | 300ms | Optimize database indexing |
| **Reranking** | 400ms | 700ms | Scale cross-encoder GPU size |
| **vLLM First Token** | 800ms | 1500ms | Increase continuous batching limits |
| **vLLM Stream (p95)**| 2000ms | 3500ms | Limit max tokens generated |
| **Entailment Check** | 800ms (concurrent) | 3500ms | Run on separate GPU worker |
| **Total Target** | **< 5.0s** | **3500-4500ms** | Check pipeline bottlenecks |

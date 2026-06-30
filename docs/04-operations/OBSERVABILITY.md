# Observability & Alerts

## 1. Prometheus Metrics Exporter
The backend exposes the following metrics:
- `gpu_queue_depth`: Tracks queued generation requests on vLLM.
- `reranker_latency_ms`: Duration of reranking passes.
- `qdrant_query_latency_ms`: Duration of vector searches.
- `entailment_failure_rate`: Rate of failed sentence checks (indicating possible hallucinations).

## 2. Grafana Dashboards
The SRE dashboard tracks:
- Average query latencies.
- Cache hit ratios.
- Vector database size.

## 3. Alerts Thresholds
- **Warning**: `gpu_queue_depth > 15` for 1 minute.
- **Critical**: `reranker_latency_ms > 1000ms` for 2 consecutive minutes.

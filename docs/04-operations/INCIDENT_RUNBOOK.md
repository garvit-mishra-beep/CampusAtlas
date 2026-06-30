# Incident Response Runbook

This document outlines mitigation steps for operational failures.

## 1. GPU Queue Saturation
- **Symptom**: `gpu_queue_depth` alert triggers. Latencies exceed 8.0s.
- **Diagnosis**: Run `docker compose logs vllm` to check batch capacity constraints.
- **Mitigation**: Scale the ECS task count or increase vLLM worker nodes on Modal.

## 2. High Grounding Failure Rate
- **Symptom**: Spike in queries returning the `"Information not found in the university knowledge base."` string.
- **Diagnosis**: Check if Qdrant collection is accessible or if file paths failed to load.
- **Mitigation**: Restart Qdrant nodes and verify document checksum records in Postgres.

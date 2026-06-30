# Operational Cost Model (Draft)

This document provides a cost breakdown for hosting the SLM infrastructure.

## 1. Inference Costs (vLLM on Modal)
- **Model**: Qwen2.5-14B-Instruct.
- **Host**: A100 GPU instance ($2.20/hour active runtime).
- **Average Cost per Query**: ~$0.005 (assuming active batching).

## 2. Storage Costs
- **Qdrant Vector DB**: ~$100/month for cluster hosting.
- **PostgreSQL Database**: ~$50/month.
- **AWS S3 Storage**: ~$10/month.

## 3. Pricing Matrix
Estimated license cost model per university seat: **$2.00/student/year** to cover computing overheads.

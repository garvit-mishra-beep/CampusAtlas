# Active Model Registry

The following models are used in the SLM production query and ingestion pipelines:

| Model ID | Version / Checkpoint | Role | serving Layer | Context Window | HW Requirement | Fallback Model |
|---|---|---|---|---|---|---|
| **`bge-large-en-v1.5`** | `BAAI/bge-large-en-v1.5` | Dense Embedding | sentence-transformers | 512 | CPU / Single T4 | None |
| **`bge-reranker-v2-m3`** | `BAAI/bge-reranker-v2-m3` | Reranker (Cross-Encoder) | TEI / Custom | 8192 | 1x Nvidia T4 | None |
| **`Qwen2.5-14B-Instruct`** | `qwen/Qwen2.5-14B-Instruct` | Primary Generation | vLLM / Modal | 32768 | 1x A100 (40GB) | Llama-3.1-8B-Instruct |
| **`Llama-3.1-8B-Instruct`** | `meta/Llama-3.1-8B-Instruct` | Fallback / Entailment check | vLLM / Baseten | 131072 | 1x Nvidia A10G | None |

## Upgrade / Deprecation Policy
1. Models are updated only after passing the automated validation suite defined in [PROMPT_REGRESSION.md](PROMPT_REGRESSION.md).
2. The old model server must run concurrently for 7 days during deployment to allow seamless rollout.

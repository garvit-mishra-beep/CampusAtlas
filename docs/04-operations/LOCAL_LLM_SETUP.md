# Local LLM Serving

For local development without accessing Modal/Baseten cloud GPU hosting:

## 1. Setup Local LLM Exporter (llama.cpp or Ollama)
Deploy a local Ollama server running Llama-3.1-8B-Instruct or Qwen2.5-7B-Instruct.

```bash
ollama run qwen2.5:7b-instruct
```

## 2. Configure Backend Integration
In your local `.env` file, point vLLM configurations to the local server endpoint:

```ini
VLLM_API_URL=http://localhost:11434/v1
```

## 3. Known Limitations
- Reranking cross-encoders might run slowly on CPUs.
- Entailment classification checks will have increased latency compared to cloud GPUs.

# Grounding Failure — Root Cause Analysis

## Classification

**Configuration Issue:** Default `GENERATION_MODEL` set to `ollama/llama2` which is not available in the local Ollama instance.

## Evidence

1. `backend/app/core/config.py:58` — Default model is `"ollama/llama2"`
2. `ollama list` confirms `llama2:latest` is NOT installed; `gemma3:4b` is available.
3. Runtime test: `litellm.completion(model="ollama/llama2")` raises `OllamaException: model 'llama2' not found`
4. `backend/app/generation/service.py:140-149` — Exception handler returns fallback answer `"Information not found in the university knowledge base."` with `confidence=0.0`
5. `backend/evaluation/runners/grounding_eval.py:156` — Grounding check requires `confidence >= 0.7 AND len(citations) > 0`
6. Fallback answer has `confidence=0.0` and `citations=[]` → all 13 questions marked `unsupported`

## Execution Path

```
User Question
  → HybridRetriever.search() [SUCCESS — returns documents]
  → GenerationService.generate_answer()
    → PromptBuilder.build_qa_prompt() [formats context with [Source X]]
    → litellm.completion(model="ollama/llama2") [FAILS — model not found]
    → Exception handler [returns fallback with confidence=0.0]
  → GroundingVerifier.verify_answer() [receives fallback text]
  → Grounding check: confidence=0.0 < 0.7 AND citations=0 → "unsupported"
```

## Fix

Change `GENERATION_MODEL` from `ollama/llama2` to `ollama/gemma3:4b` (an available model):

**Files Modified:**
- `backend/.env` — Add `GENERATION_MODEL=ollama/gemma3:4b`

**Expected Impact:** Generation pipeline produces grounded answers with [Source X] citations. Confidence ≥ 0.7 for all questions where retrieved context is sufficient.

## Files

| File | Line | Role |
|------|------|------|
| `backend/app/core/config.py` | 58 | Default model definition |
| `backend/app/generation/service.py` | 38 | Model loaded from settings |
| `backend/app/generation/service.py` | 92-99 | LLM completion call |
| `backend/app/generation/service.py` | 140-149 | Exception → fallback path |
| `backend/evaluation/runners/grounding_eval.py` | 156 | Grounding assessment threshold |

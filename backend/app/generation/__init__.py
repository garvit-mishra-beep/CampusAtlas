"""Grounded Generation (Phase 8) — the first LLM in CampusAtlas.

Transforms the Phase 7 `ContextPackage` into a trustworthy, grounded, cited
natural-language response. The LLM only *communicates* retrieved evidence; it
never retrieves, reasons beyond evidence, or completes from model memory. If the
evidence is insufficient, the answer is the fixed
`"Information not found in the university database."`

Layering mirrors the retrieval/reranking/context packages:

* `constants`   — the canonical refusal sentinel.
* `types`       — domain vocabulary (no provider SDK).
* `errors`      — recoverable (→ refuse) vs client errors.
* `provider`    — the `LLMProvider` seam; business logic depends on THIS.
* `openai_compatible` — the one HTTP adapter (OpenAI/Ollama/vLLM/OpenRouter).
* `prompt`      — deterministic, versioned prompt construction (pure).
* `grounding`   — per-sentence grounding: citations + numbers + lexical (pure).
* `citations`   — resolve `[n]` markers to package citations (pure; no fabrication).
* `injection`   — detect prompt-injection patterns in evidence (pure; detect only).
* `metrics`     — structured metric records; never logs secrets/evidence.
* `evaluation`  — groundedness / faithfulness / hallucination harness (no LLM).
"""

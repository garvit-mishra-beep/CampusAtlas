"""Context Assembly (Phase 7).

Transforms the reranked evidence (Phase 6) into the evidence *package* the future
Grounded Generation engine (Phase 8) will consume. It NEVER modifies, rewrites,
summarizes, or paraphrases evidence — it validates, expands (parent/child),
reconstructs (tables/lists), de-duplicates, losslessly compresses, budgets by
tokens, validates citations, and orders. Every decision is recorded.

Layering mirrors the retrieval/reranking packages:

* `types`          — domain vocabulary (no SQLAlchemy, no LLM).
* `errors`         — fail-closed vs recoverable taxonomy.
* `tokens`         — deterministic token counting (reuses the chunking estimator).
* `citation`       — build + completeness-check citations (pure).
* `reconstruction` — merge split table/list chunks back together (pure).
* `rule_exception` — group rule/exception/definition so they never separate (pure).
* `dedup`          — remove duplicate/overlapping blocks (pure).
* `compression`    — lossless compression (pure).
* `ordering`       — deterministic context ordering (pure).
* `budget`         — token-budget fitting that never splits a group (pure).
* `confidence`     — context confidence score (pure, no LLM).
* `metrics`        — structured metric records; never logs evidence.
* `evaluation`     — completeness / citation / hierarchy / integrity harness.
"""

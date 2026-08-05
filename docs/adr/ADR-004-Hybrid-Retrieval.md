# ADR-004: Hybrid Retrieval with RRF Fusion

**Status:** Accepted
**Related:** `05_RAG_PIPELINE.md` §3, ADR-003 (BGE-M3)

## Context

Regulatory and administrative text mixes semantic questions ("what happens if I miss an exam") with exact-term questions ("what does Section 4.2 say," "what's the 75% threshold based on"). Dense-only retrieval handles the first well and the second poorly.

## Decision

Retrieve using both dense (semantic) and sparse (lexical) search in parallel, and merge the two ranked lists using Reciprocal Rank Fusion (RRF):

$$
\text{score}(d) = \sum_{r \in \{\text{dense},\ \text{sparse}\}} \frac{1}{k + \text{rank}_r(d)}
$$

## Alternatives Considered

**Dense-only retrieval.** Simpler, one less code path.
**Rejected because:** demonstrably weak on exact-term and numeric queries central to this domain (PRD §10.2's stated rationale) — a wrong or missing answer to "what's the attendance threshold" has real consequences (PRD §2), so this isn't a tradeoff worth taking to save engineering effort.

**Hand-tuned weighted score** (e.g. `0.6 * dense_score + 0.4 * sparse_score`) instead of RRF.
**Rejected because:** dense cosine similarity and sparse inner-product scores aren't on comparable scales, so a weighted combination needs constant re-tuning as either model changes. RRF operates on *rank*, not raw score, so it needs no cross-scale calibration and no tuning parameter beyond the single damping constant $k$.

## Consequences

* $k$ (default 60) and the top-N/top-K values at each pipeline stage (`05_RAG_PIPELINE.md` §3.2) are still open tuning decisions — this ADR fixes the *method*, not the *numbers*. See `02_TRD.md` §11, Open Decisions.
* If BGE-M3 (ADR-003) is ever replaced with a dense-only model, this ADR needs revisiting — RRF fusion assumes two independently meaningful ranked lists exist.

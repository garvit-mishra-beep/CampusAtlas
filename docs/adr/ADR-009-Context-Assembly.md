# ADR-009: Context Assembly — Contract, Boundaries & Deviations

**Status:** Accepted
**Related:** `ADR-008-Cross-Encoder-Reranking.md` (produces the input), `05_RAG_PIPELINE.md` §2, §5 (chunking meaning-preservation, grounding), `04_DATABASE.md` §1.3 (chunk hierarchy/structure), PRD §4.2 (near-verbatim)

## Context

Phase 6 produces a reranked, governed evidence list. Before generation (Phase 8),
that evidence must become a single **context package**: validated, expanded where
useful, reconstructed (split tables/lists rejoined), de-duplicated, losslessly
compressed, budgeted by tokens, citation-checked, and ordered to read naturally.

"A weak context cannot be fixed by a better prompt." The danger is that an
assembler, given latitude, starts *editing* evidence — summarizing to fit a
budget, paraphrasing to merge, dropping a citation to save tokens. This ADR
records the boundaries that forbid that, and the deviations taken.

## Decision

### Evidence is never modified (rules #1–#3)

An `EvidenceBlock` wraps a `Chunk`; `block.text` is either the chunk's **verbatim**
content or a deterministic re-render of its **verbatim** `structured_content` (a
reconstructed table/list) or a **verbatim** concatenation (opt-in merge). There is
no code path that summarizes, paraphrases, rewrites, or infers. The chunk objects
are never mutated.

### Governance and citations are re-validated, never weakened (rules #4, #5)

`EvidenceValidationService` re-checks every candidate against live
`document_versions` (`AssemblyRepository.load_governed`) and swaps in the fresh
governed chunk. Every expansion read also goes through the governed query, so a
parent from a superseded version can never enter. `CitationValidationService`
fails closed if any surviving block lost a citation identifier.

### Rule–exception pairs never separate (rule #6)

`RuleExceptionService` assigns a shared `group_id` to the rule/exception/definition
blocks of a section; budget and ordering treat a group as an atom — kept whole,
dropped whole, ordered contiguously.

### The token budget never truncates blindly (rule #8)

`fit_budget` admits **whole groups** by priority (retrieved before expanded, then
best cross-encoder rank). It never splits a group. If the single most-critical
group alone exceeds the budget, it is kept and the package is flagged
`over_budget` — see deviation D5.

### Deterministic and explainable (rules #9, #10)

Every stage records `AssemblyDecision`s; all sort keys end in the chunk id. The
same request against the same corpus yields byte-identical packages. The package
is the *only* input Phase 8 accepts.

## Documented deviations

| # | Deviation | Resolution |
|---|---|---|
| D1 | §8 "merge adjacent chunks" vs "never modify evidence" | Merge = verbatim `"\n\n"`-join of consecutive same-version chunks, citations unioned. Lossless. Off by default (`CONTEXT_MERGE_ADJACENT=false`). |
| D2 | §22 "fail closed rather than incomplete" vs empty input | **No evidence** (empty rerank) → valid `ContextPackage(sufficient=false)` so Phase 8 short-circuits to the fixed "not found" (docs/05 §5). Only *invalid* evidence (governance/citation) fails closed with `ContextAssemblyError`. |
| D3 | §12 "context confidence" undefined in docs | `mean(calibrated cross-encoder score of blocks) × citation_coverage`; degrades to a fixed retrieval-only prior when reranking fell back. Deterministic, no LLM. |
| D4 | §3 expansion "when appropriate" | Parent expansion default depth 1, max 2 parents; child expansion default **off** (a broad section can explode context). All env-configurable. |
| D5 | §21 latency (<80ms) & the budget | Assembly is pure + one bounded governed expansion query. The token budget is **soft for the single top group** (kept even if over) to honour rule #8; `over_budget` is a metric, not a failure. |
| D6 | §4 "footnote" preservation | There is no `FOOTNOTE` chunk type — footnotes are folded into prose at ingest (Phase 3B), so they already travel with their paragraph. Grouping covers RULE/EXCEPTION/DEFINITION. |
| D7 | §16 second "CandidateValidationService" | Named `EvidenceValidationService` (validates evidence) + `CitationValidationService` (validates citations) — retrieval/reranking already own `CandidateValidationService`/`RerankValidationService`. |

## Consequences

* The `ContextPackage` (ordered blocks, citations, token count, confidence,
  sufficiency, full trace) is the frozen contract Phase 8 consumes; no prompt,
  LLM, or generation logic exists here.
* Assembly runs in the API request path, composing `HybridRerankingService`
  (which composes retrieval) — no new model dependency.
* Revisit if a semantic (NLI-based) same-priority conflict detector is added
  (still deferred, docs/02 §11), or if the budget must become hard (then the top
  group would need pre-generation summarization, which is a Phase 8 concern).

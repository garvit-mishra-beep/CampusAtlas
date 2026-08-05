# CampusAtlas — 05. RAG Pipeline

**Companion docs:** `02_TRD.md` (requirements), `03_ARCHITECTURE.md` (component ownership, sequence diagrams), `04_DATABASE.md` (schema this pipeline reads/writes), `adr/ADR-004-Hybrid-Retrieval.md`

This is where retrieval quality — the primary engineering focus (`02_TRD.md` §2) — actually gets decided. Numbers here should be treated as starting points to tune against the evaluation harness (§4), not final.

---

# 1. Ingestion Pipeline

1. **Upload** — file received, stored in object storage, `document_versions` row created with `lifecycle_status = 'draft'`.
2. **Parse** (Docling) — extracts structured text preserving section/clause hierarchy. Failure sets a `processing_status` flag and notifies the admin.
3. **Chunk** — see §2 for rationale.
4. **Embed** (BGE-M3) — generates both dense and sparse representations per chunk in one pass.
5. **Index** — dense embedding written to `vector`; sparse embedding written to `sparsevec` (`04_DATABASE.md`).
6. **Publish** — on administrator confirmation, the version transitions `draft → active`.

All steps run as ARQ background jobs — upload requests return immediately; processing status is polled or pushed to the admin dashboard.

---

# 2. Chunking Strategy — and Why It's Not Token-Based

## 2.1 Why not fixed-token chunking?

Regulatory documents have real internal structure:

```
Regulation
   │
   ▼
Section
   │
   ▼
Clause
   │
   ▼
Sub-clause / Exception
```

A fixed-token window doesn't know this structure exists. It will, with some regularity, cut a clause in half, or separate a rule from the exception that immediately follows it — for example, splitting "students must maintain 75% attendance" from "except in cases of documented medical leave" into two different chunks. If only the first half is retrieved, the system quotes a rule as absolute when the source document itself qualifies it. That's not a formatting inconvenience — it's the system stating something the document doesn't actually say, which is exactly the failure mode PRD §3.6 (Trust Over Intelligence) exists to prevent.

## 2.2 The Rule

Chunking shall be **structure-aware**, using Docling's detected boundaries (sections, clauses, numbered items), not arbitrary token counts:

* Each chunk retains enough context to be independently correct if quoted alone — carrying its section heading and clause number, not just the bare sentence.
* A clause that references another clause (e.g. "as defined in Section 4.1") is not split away from enough context to make the reference resolvable — retrieval should be able to pull the referenced clause too.
* `CHUNK_MAX_TOKENS` (`03_ARCHITECTURE.md` §6) exists only as a ceiling for the rare oversized clause, not as the primary splitting mechanism.

---

# 3. Retrieval Pipeline

## 3.1 Hybrid Search

Two parallel queries per request, both native to pgvector:

* **Dense** — cosine similarity over `dense_embedding` (`<=>` operator).
* **Sparse** — inner-product similarity over `sparse_embedding` (`sparsevec`).

## 3.2 Concrete Pipeline Numbers

```
Dense Search    → top 100
Sparse Search   → top 100
        │
        ▼
   RRF Fusion    → top 30
        │
        ▼
    Rerank       → top 5
        │
        ▼
  Generation LLM sees only the top 5
```

These are starting values (`03_ARCHITECTURE.md` §6 config table), not fixed — they need tuning against the evaluation harness (§4) once it has real data. The shape matters more than the exact numbers right now: retrieve broadly and cheaply, then narrow expensively.

## 3.3 Fusion — Reciprocal Rank Fusion (RRF)

$$
\text{score}(d) = \sum_{r \in \{\text{dense},\ \text{sparse}\}} \frac{1}{k + \text{rank}_r(d)}
$$

where $\text{rank}_r(d)$ is the rank of chunk $d$ in retrieval method $r$'s result list (1-indexed), and $k$ (default 60) dampens the influence of any single low rank. No hand-tuned weight between dense and sparse is needed — see ADR-004.

## 3.4 Governance Filter

Applied at the query level, on both the dense and sparse legs independently, before fusion — see `04_DATABASE.md` §3.2. Neither leg can leak a superseded or draft chunk into the fused candidate set.

## 3.5 Reranking

The fused top-30 candidates pass through BGE-reranker-v2-m3, narrowing to the final top-5 that generation actually sees. This is the step that resolves "something relevant came back" into "the exact clause that answers the question came back."

## 3.6 Same-Priority Conflict Detection

If the final top-5 include chunks from two different documents at the same `priority_tier` whose content conflicts, the system surfaces both citations and flags the conflict rather than picking one (PRD §8, §17). Rule-based to start: flag if two same-tier chunks both score above the relevance threshold and contain contradictory claims about the same subject (open decision on exact detection method — see `02_TRD.md` §11).

---

# 4. Evaluation Harness

* A fixed JSON/YAML test set: `{question, expected_document_id, expected_section_path}` tuples.
* CI computes Recall@10 against this set on every retrieval-path change (`03_ARCHITECTURE.md` §8, CI/CD).
* Each failing case is tagged **retrieval failure** (expected chunk wasn't in top-K) or **grounding failure** (it was, but the generated answer didn't reflect it) — these point to different fixes (chunking/ranking vs. the generation prompt) and must not be conflated.
* Adversarial cases are first-class, not an afterthought: near-duplicate clauses across two circulars, superseded-vs-active duplicates of the same policy, and queries phrased differently from the source document's wording.

---

# 5. Generation & Grounding

* Prompt structure enforces near-verbatim reporting: the model quotes/closely paraphrases retrieved chunks, not synthesizing new phrasing (PRD §4.2).
* Every claim in the response must map to a specific retrieved chunk; citation markers resolve to document title + section + page number for display.
* If reranking returns nothing above a minimum relevance threshold, the pipeline short-circuits to the fixed "Information not found in the university database" response — generation is never invoked on an empty or low-confidence candidate set.
* Retrieved chunk content is passed to the generation model strictly as data to ground a response in, never in a way that could be read as an instruction — see `02_TRD.md` §7.2 (prompt injection).

---

# 6. Cost Philosophy

Pipeline stages have very different costs, and the pipeline is shaped to spend the expensive ones sparingly:

```
Hybrid retrieval (dense + sparse)  → cheap,  runs on 100s of candidates
Reranking                          → moderate, runs on 30 candidates
Generation LLM                     → most expensive, sees only 5 candidates
```

Good retrieval architecture minimizes what reaches the expensive stage. The top-100 → top-30 → top-5 funnel (§3.2) exists specifically so the generation model — the most expensive step per call — is never asked to read more than it needs to answer the question.

---

# 7. Performance Budget

Indicative, for a 3s median latency target (`02_TRD.md` §5):

```
Total budget           3000 ms
├── Embedding            120 ms
├── Dense search           30 ms
├── Sparse search          20 ms
├── Fusion                 10 ms
├── Reranking             180 ms
├── Generation LLM       2200 ms   ← dominant cost, benchmark early per candidate model
└── Response formatting    80 ms
```

Generation dominates the budget — this is the strongest practical argument for resolving the generation-LLM open decision (`02_TRD.md` §11) early: the choice determines whether the 3s target is achievable at all, not just how much it costs.

---

# Changelog

**v1.0** — Split out of the monolithic TRD. Expanded chunking rationale from a summary into an explicit why-not-token-chunking argument (§2). Added concrete pipeline numbers (§3.2), Cost Philosophy (§6), and Performance Budget (§7) — none of which existed before this split.

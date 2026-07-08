# PHASE0_REPOSITORY_FORENSICS.md

## Repository Overview
Root of the CampusAtlas repository (as of commit <current HEAD>).

```
.
├── .claude/
├── .git/
├── .github/
├── .gitignore
├── EXECUTIVE_SUMMARY.md
├── IMPLEMENTATION_SEQUENCE.md
├── PHASE0_EVALUATION_IMPLEMENTATION.md
├── PHASE1_SPARSE_RETRIEVAL_IMPLEMENTATION.md
├── PRIORITIZED_IMPLEMENTATION_PLAN.md
├── RAG_FORENSIC_AUDIT.md
├── README.md
├── RESEARCH_GRADE_RAG_ROADMAP.md
├── RETRIEVAL_ARCHITECTURE_MAP.md
├── RETRIEVAL_WEAKNESS_REPORT.md
├── RISK_ASSESSMENT.md
├── backend/
├── docs/
├── frontend/
├── infrastructure/
├── scratch/
├── tests/
└── validate_generation.py
```

### Backend Structure
```
backend/
├── alembic/
├── app/
│   ├── api/
│   ├── core/
│   ├── db/
│   ├── generation/
│   ├── ingestion/
│   ├── models/
│   ├── retrieval/
│   ├── storage/
│   └── __init__.py
├── evaluation/
│   ├── datasets/
│   ├── golden_queries.json
│   ├── runners/
│   └── __init__.py
├── tests/
├── worker.py
└── __init__.py
```

### Relevant Files for Evaluation
| File Path | Lines | Purpose | Recommendation |
|-----------|-------|---------|----------------|
| `backend/evaluation/runners/retrieval_eval.py` | 1‑273 | Retrieval‑only eval (Recall@K, MRR, NDCG). Uses `HybridRetriever`. | Extend to include additional metrics (MAP, citation accuracy, hallucination rate) and expose as reusable functions. |
| `backend/evaluation/runners/full_eval.py` | 1‑~300 | Orchestrates all evaluation runners (retrieval, grounding, citation, governance, unknown). | Keep as entry point; refactor to call new modular metric functions. |
| `backend/evaluation/runners/grounding_eval.py` | 1‑~200 | Grounding evaluation using `GroundingVerifier`. | Reuse its grounding logic for hallucination rate. |
| `backend/evaluation/runners/citation_eval.py` | 1‑~200 | Citation‑accuracy evaluation. | Reuse for citation accuracy metric. |
| `backend/evaluation/datasets/golden_set.json` | — | Ground‑truth dataset (question → expected doc IDs). | Use as base for the 200‑question dataset; expand with new fields. |
| `backend/evaluation/datasets/known_questions.json` | — | Questions with known answers. | Can be filtered for difficulty labeling. |
| `backend/evaluation/datasets/unknown_questions.json` | — | Questions expected to return “information not found”. | Use for hallucination/grounding tests. |
| `backend/evaluation/datasets/governance_tests.json` | — | Governance/compliance queries. | Keep for domain‑specific tagging. |
| `backend/app/retrieval/hybrid/hybrid_retriever.py` | — | Core retrieval pipeline (dense + sparse + RRF + optional re‑rank). | No change needed for Phase 0; will be called by evaluation harness. |
| `backend/app/generation/grounding.py` | — | Grounding verifier (sentence‑level similarity). | Reuse for hallucination rate & grounding accuracy. |
| `backend/app/generation/service.py` | — | Generation service (LLM call + grounding). | Used for end‑to‑end latency & generation quality. |
| `backend/tests/test_*` | — | Unit tests. | Add unit tests for new metric functions. |

### Ownership Map
| Component | Primary Owner |
|-----------|---------------|
| Evaluation runners (`backend/evaluation/runners/`) | ML / QA Engineer |
| Dataset files (`backend/evaluation/datasets/`) | Data Engineer / SME |
| Retrieval core (`backend/app/retrieval/`) | Retrieval Engineer |
| Generation & grounding (`backend/app/generation/`) | ML Engineer |
| Configuration (`backend/app/core/config.py`) | Platform Engineer |
| CI/CD (GitHub Actions) | DevOps Engineer |

### Dependency Map (Simplified)
```
Evaluation Runner
   → Retrieval Module (HybridRetriever)
   → Grounding Module (GroundingVerifier)
   → Generation Service (LLM via LiteLLM)
   → Config (settings)
   → Dataset Loader (JSON)
   → Metric Engine (pure Python)
```

### Import Graph (Key Files)
- `retrieval_eval.py` imports:
  - `HybridRetriever` (`app.retrieval.hybrid.hybrid_retriever`)
  - `classify_query` (`app.retrieval.classification.classifier`)
- `grounding_eval.py` imports:
  - `GroundingVerifier` (`app.generation.grounding`)
- `full_eval.py` imports (via subprocess) all runner scripts.
- No circular dependencies observed.

### Execution Flow (Current)
1. User runs a runner script (e.g., `retrieval_eval.py`).
2. Script loads golden set JSON.
3. For each query:
   - Classifies intent (logging only).
   - Calls `HybridRetriever.search()` (dense + sparse + RRF + optional re‑rank).
   - Retrieves ranked list of document IDs.
   - Computes Recall@K, MRR, NDCG.
4. Aggregates results, prints summary.

### Dead Code / Unused Components
- `backend/evaluation/runners/unknown_questions_eval.py`: duplicates logic of `grounding_eval.py` for “information not found” cases; could be merged.
- `backend/evaluation/runners/governance_eval.py`: may be called only from `full_eval.py`; verify usage.
- `backend/evaluation/datasets/known_questions.json` and `unknown_questions.json`: not referenced by any runner; likely dead or intended for future use.
- In `backend/app/ingestion/parsers/`, `base.py` defines abstract parser; all concrete parsers exist – no dead code.

### Reusable Components
- `backend/evaluation/runners/retrieval_eval.py`: core retrieval metric functions (`calculate_recall_at_k`, `calculate_mrr`, `calculate_ndcg_at_k`) are pure and can be imported.
- `backend/evaluation/runners/grounding_eval.py`: contains `evaluate_grounding` function that computes grounding accuracy using `GroundingVerifier`.
- `backend/evaluation/runners/citation_eval.py`: contains citation‑accuracy logic.
- `backend/app/generation/grounding.py`: `GroundingVerifier.verify_answer` and `extract_citations` – reusable for grounding & citation metrics.
- `backend/app/core/config.py`: provides `settings` (REDIS_URL, QDRANT_URL, etc.) – reuse for any data‑access layer.

### Hidden Technical Debt
- **Hard‑coded paths**: All resolver scripts use `os.path.join(os.path.dirname(__file__), '..', '..')` to reach the `app` module. Fragile if script location changes.
- **Metric duplication**: Each runner re‑implements similar aggregation logic (averaging, printing). Should be consolidated into a shared `metrics` module.
- **Dataset schema variance**: Different JSON files have different fields (e.g., `golden_set.json` vs. `known_questions.json`). No unified schema leading to parsing fragility.
- **Logging configuration**: Each script sets up its own `basicConfig`; can cause duplicate logs when imported.
- **No type hints** in many functions; reduces IDE support.
- **Evaluation relies on `numpy`** only for `np.log2` in NDCG; could be replaced with `math.log2` to reduce dependency.
- **No versioning** of datasets; updates are overwritten without history.
- **Missing CI integration**: No GitHub Actions workflow to run evaluations on PRs.

All of the above should be addressed in the Phase 0 implementation (see subsequent design documents).
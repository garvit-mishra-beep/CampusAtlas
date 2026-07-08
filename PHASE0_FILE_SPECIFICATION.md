# PHASE0_FILE_SPECIFICATION.md

## Evaluation Directory Layout
```
evaluation/
├── datasets/
│   ├── admissions.json
│   ├── attendance.json
│   ├── exams.json
│   ├── fees.json
│   ├── scholarships.json
│   └── hostel.json
├── benchmark.py
├── metrics.py
├── retrieval_eval.py
├── reports/
│   ├── 2026-07-04-baseline.html
│   └── ... (timestamped)
└── __init__.py
```

### File Descriptions

#### `evaluation/datasets/*.json`
- **Purpose**: Store ground‑truth question sets per domain.
- **Schema** (see `PHASE0_DATASET_ENGINEERING.md` for details):
  - `question_id`: UUID string.
  - `question`: Natural language question.
  - `gold_doc_ids`: List of UUID strings that fully answer the question.
  - `metadata_filters`: Optional object with keys `department`, `semester`, `document_type` (values string or null).
  - `expected_snippets`: Optional list of objects for citation‑accuracy validation (`doc_id`, `text_fragment`, `offset_start`, `offset_end`).
- **Format**: Pretty‑printed JSON with 2‑space indentation.
- **Location**: Must reside directly under `evaluation/datasets/`.
- **Versioning**: Tracked in Git; large files can use Git LFS if needed.

#### `evaluation/metrics.py`
- **Purpose**: Pure‑Python metric implementations.
- **Public Functions**:
  - `recall_at_k(retrieved_ids: List[str], gold_ids: Set[str], k: int) -> float`
  - `mean_reciprocal_rank(retrieved_ids: List[str], gold_ids: Set[str]) -> float`
  - `ndcg_at_k(retrieved_ids: List[str], gold_ids: Set[str], k: int) -> float`
  - `mean_average_precision(retrieved_ids: List[str], gold_ids: Set[str]) -> float`
  - `citation_accuracy(cited_ids: List[str], gold_ids: Set[str]) -> float`
  - `grounding_accuracy(answer_sentences: List[str], retrieved_chunks: List[str]) -> float`
  - `hallucination_rate(answer_sentences: List[str], retrieved_chunks: List[str]) -> float`
- **Dependencies**: Only Python standard library (`math`, `typing`).
- **Testing**: Unit tests in `tests/test_evaluation_metrics.py`.

#### `evaluation/benchmark.py`
- **Purpose**: Orchestrates the full evaluation pipeline.
- **Key Sections**:
  1. **Config Loader**: Reads `.env` for `API_BASE_URL` (default `http://localhost:8000`) and optional `API_KEY`.
  2. **HTTP Client**: `httpx.AsyncClient` with timeout 30 s, 3‑retry with back‑off.
  3. **Dataset Loader**: `load_all_json(path: Path) -> Dict[str, List[Dict]]`.
  4. **Query Loop**: For each question:
     - Build payload (`query`, plus any metadata filters).
     - POST `/query`, parse JSON.
     - Extract `results`, sort by `score` descending → `retrieved_ids`.
     - If `citations` present, extract cited document IDs.
     - Compute metrics via `metrics.py`.
     - Optionally run local grounding verification using `GroundingVerifier`.
  5. **Aggregation**: Compute mean and 95 % CI (bootstrap 1000 resamples) per metric per dataset and overall.
  6. **Reporting**:
     - Generate HTML report with embedded base64 matplotlib charts.
     - Write JSON summary to `evaluation/reports/baseline.json` when CI mode is off.
  7. **CI Mode**: If `CI=true` env var set, compare to `baseline.json`; exit with non‑zero if any metric regresses > 2 % absolute.
- **Entry Point**: `if __name__ == "__main__": asyncio.run(run_benchmark())`.
- **Dependencies**: `httpx`, `python‑dotenv`, `numpy` (only for bootstrap; can be replaced with pure Python if desired).

#### `evaluation/retrieval_eval.py`
- **Purpose**: Retrieval‑only evaluation (bypasses generation).
- **Key Features**:
  - Imports `HybridRetriever` directly from `app.retrieval.hybrid.hybrid_retriever`.
  - Defines `_retrieve_only(query, filters)` that calls `HybridRetriever.search()` and returns ranked document IDs.
  - Reuses metric functions from `metrics.py` (Recall@K, MRR, nDCG, MAP).
  - Outputs same report format as `benchmark.py` but without generation‑related metrics.
- **Use Case**: Fast iteration when tuning sparse/dense retrieval or chunking parameters.
- **Dependencies**: Same as `benchmark.py` plus the retrieval module.

#### `evaluation/reports/`
- **Purpose**: Store timestamped evaluation reports and the CI baseline.
- **Contents**:
  - `YYYY-MM-DD-HHMM.html`: Full HTML report for a specific run.
  - `baseline.json`: JSON summary of the latest approved baseline (updated only on `main` after manual review).
  - Optional: `baseline.html` for visual diff.
- **Naming Convention**: Reports use UTC timestamp to ensure chronological ordering.
- **Retention**: Old reports are kept for historical comparison; can be pruned via CI cleanup script if desired.

#### `__init__.py`
- **Purpose**: Makes `evaluation` a Python package (allows `from evaluation import metrics` etc.).
- **Content**: Can be empty or expose version information.

### Cross‑File Relationships
- `benchmark.py` and `retrieval_eval.py` both import from `metrics.py`.
- Both scripts may import `GroundingVerifier` from `app.generation.grounding` for optional local verification.
- Dataset JSONs are consumed by both scripts via a shared loader function (could be factored into a utility module).

### Naming & Style Guidelines
- Use `snake_case` for variables and functions.
- Prefix private helper functions with `_`.
- Keep line length ≤ 100 characters.
- Include type hints for all public functions.
- Write docstrings following the NumPy/Google style.
- Avoid hard‑coded paths; derive paths relative to `__file__` or use environment variables.
# Phase 0 – Evaluation Framework Implementation Blueprint

## Goal
Create a reproducible, automated benchmark suite that measures retrieval and generation quality on a curated set of ~500 university‑policy questions. The suite will be run locally, in CI, and before/after any retrieval changes.

## Directory Structure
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
└── reports/
    ├── 2026-07-04-baseline.html
    └── ... (timestamped)
```

### 1. Datasets
Each JSON file contains a list of objects with the following schema:

```json
{
  "question_id": "string (uuid)",
  "question": "string",
  "gold_doc_ids": ["string (uuid)", ...],
  "metadata_filters": {
    "department": "string|null",
    "semester": "string|null",
    "document_type": "string|null"
  },
  "expected_snippets": [   // optional, for citation‑accuracy validation
    {
      "doc_id": "string",
      "text_fragment": "string",
      "offset_start": int,
      "offset_end": int
    }
  ]
}
```

- `gold_doc_ids` are the documents that **fully** answer the question (as determined by SMEs).  
- `metadata_filters` allow testing of filtered retrieval (e.g., only syllabus documents).  
- `expected_snippets` used for citation‑accuracy metric (exact string match within retrieved chunk).  

#### Generation Guidelines (to be run once by SMEs)
1. Collect source documents from the university knowledge base (handbook, syllabi, policies).  
2. For each source, write 1‑3 questions that can be answered solely from that document.  
3. Record the document UUID (from the ingestion pipeline) as `gold_doc_ids`.  
4. Add relevant metadata filters (e.g., department = “Computer Science”, semester = “Fall 2024”, document_type = “syllabus”).  
5. Optionally highlight the exact snippet that contains the answer; store offsets for later validation.  

All datasets are version‑controlled (Git LFS if needed) and stored under `evaluation/datasets/`.

### 2. Core Modules

#### `metrics.py`
Pure‑Python functions that take retrieved doc IDs and gold IDs and return standard IR metrics.

```python
def recall_at_k(retrieved_ids: List[str], gold_ids: Set[str], k: int) -> float:
    """Recall@k = |retrieved_topk ∩ gold| / |gold|"""
    if not gold_ids:
        return 0.0
    hits = len(set(retrieved_ids[:k]) & gold_ids)
    return hits / len(gold_ids)

def mean_reciprocal_rank(retrieved_ids: List[str], gold_ids: Set[str]) -> float:
    """MRR = 1 / rank_of_first_hit (0 if none)."""
    for i, doc_id in enumerate(retrieved_ids, start=1):
        if doc_id in gold_ids:
            return 1.0 / i
    return 0.0

def ndcg_at_k(retrieved_ids: List[str], gold_ids: Set[str], k: int) -> float:
    """Binary relevance (1 if in gold, else 0)."""
    def rel_at(i):
        return 1.0 if retrieved_ids[i] in gold_ids else 0.0
    dcg = sum(rel_at(i) / math.log2(i + 2) for i in range(min(k, len(retrieved_ids))))
    # ideal DCG: all gold docs at top
    ideal_hits = min(len(gold_ids), k)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_hits))
    return dcg / idcg if idcg > 0 else 0.0
```

Citation‑accuracy and hallucination‑rate are computed in `retrieval_eval.py` (see below) using the generation service’s grounding verifier.

#### `benchmark.py`
Orchestrates the full evaluation: loads datasets, calls the RAG API, collects metrics, writes reports.

Key components:

- **Config**: load `.env` for API base URL (`http://localhost:8000`) and optional API key.  
- **HTTP client**: `httpx.AsyncClient` with timeout 30 s, retry logic (3× with back‑off).  
- **Query loop**: for each dataset file, for each question:
  1. POST `/query` (non‑streaming) with JSON `{query, department?, tier_level?}`.  
  2. Parse response: `answer`, `results` (list of `{document_id, score}`), `citations`.  
  3. Store retrieved document IDs in order of `score` descending.  
  4. If `citations` present, extract cited doc IDs for citation‑accuracy.  
  5. Pass to metric functions.  
  6. Optionally run grounding verification locally using the same `GroundingVerifier` class (import from `app.generation.grounding`) to compute hallucination rate by comparing answer sentences with retrieved chunks’ text.  
- **Aggregation**: compute mean and 95 % confidence interval (bootstrap 1000 resamples) per metric per dataset and overall.  
- **Reporting**: generate an HTML report (`reports/YYYY-MM-DD-HHMM.html`) with tables, bar charts (via matplotlib embedded as base64), and a JSON summary for CI consumption.  
- **CI mode**: if environment variable `CI=true` is set, exit with non‑zero status if any metric drops more than 2 % absolute vs. the baseline stored in `reports/baseline.json`.

Pseudo‑code outline:

```python
async def run_benchmark():
    datasets = load_all_json(Path("evaluation/datasets"))
    all_results = []
    for ds_name, questions in datasets.items():
        for q in questions:
            resp = await client.post("/query", json=build_payload(q))
            retrieved = [r["document_id"] for r in sorted(resp["results"], key=lambda x: -x["score"])]
            gold = set(q["gold_doc_ids"])
            metrics = compute_metrics(retrieved, gold, resp.get("citations", []), q)
            all_results.append({**q, "dataset": ds_name, **metrics})
    report = generate_report(all_results)
    report.save_to(Path(f"evaluation/reports/{datetime.now():%Y-%m-%d-%H%M}.html"))
    if os.getenv("CI"):
        baseline = load_json(Path("evaluation/reports/baseline.json"))
        if metric_regression(all_results, baseline, threshold=0.02):
            sys.exit(1)
```

#### `retrieval_eval.py`
Thin wrapper around `benchmark.py` that also runs the **retrieval‑only** path (bypassing generation) to isolate retrieval quality.  
It calls an internal helper `_retrieve_only(query, filters)` that directly uses the `HybridRetriever` class (import from `app.retrieval.hybrid.hybrid_retriever`) to avoid LLM latency and focus on recall/MRR/nDCG.  
This enables fast iteration when tuning the sparse index or chunking.

### 3. Data Flow & Dependencies

```
datasets/*.json  <--(load)-->  benchmark.py
                              |
                     (HTTP POST) --> FastAPI /query endpoint
                              |
                     <-- (JSON response)  --> metrics.py + grounding verifier
                              |
                      <-- (aggregated metrics) --> report generator
                              |
                         reports/*.html + baseline.json
```

- **No changes required** to production code for the benchmark to work; it uses the existing `/query` endpoint.  
- For retrieval‑only mode, we import the retriever directly; this is a **dev‑only** dependency (add `pytest`‑style test import).  

### 4. Testing Strategy

1. **Unit tests** (`tests/test_evaluation_*.py`):
   - Verify metric functions with known inputs/outputs.  
   - Mock the `/query` endpoint to return fabricated results and assert report correctness.  
2. **Integration test** (run locally):
   - Spin up the whole stack via `docker compose up -d`.  
   - Run `python -m evaluation.benchmark` against a small subset (≈ 20 preguntas).  
   - Ensure HTML report is generated and contains expected tables.  
3. **CI gate**:
   - Add a GitHub Action step that runs the benchmark in CI mode (`CI=true`).  
   - Action fails if any metric regresses > 2 % vs. baseline stored in the repository (`evaluation/reports/baseline.json`).  
   - Baseline is updated only on `main` after a successful manual release (gate kept by `baseline-update` workflow protected by `required reviewers`).  

### 5. Example Benchmark Output (HTML excerpt)

```html
<h2>Overall Metrics (n=500)</h2>
<table>
  <tr><th>Metric</th><th>Value</th><th>95% CI</th></tr>
  <tr><td>Recall@5</td><td>0.62</td><td>[0.58, 0.66]</tr>
  <tr><td>Recall@10</td><td>0.78</td><td>[0.74, 0.82]</tr>
  <tr><td>MRR</td><td>0.41</td><td>[0.38, 0.44]</tr>
  <tr><td>nDCG@10</td><td>0.55</td><td>[0.51, 0.59]</tr>
  <tr><td>Citation Accuracy</td><td>0.61</td><td>[0.57, 0.65]</tr>
  <tr><td>Hallucination Rate</td><td>0.23</td><td>[0.19, 0.27]</tr>
</table>

<h2>Per‑Domain Breakdown</h2>
<table>
  <tr><th>Domain</th><th>Recall@10</th><th>Hallucination</th></tr>
  <tr><td>Admissions</td><td>0.81</td><td>0.18</td></tr>
  <tr><td>Attendance</td><td>0.74</td><td>0.21</td></tr>
  <tr><td>Exams</td><td>0.70</td><td>0.26</td></tr>
  <tr><td>Fees</td><td>0.85</td><td>0.15</td></tr>
  <tr><td>Scholarships</td><td>0.77</td><td>0.20</td></tr>
  <tr><td>Hostel</td><td>0.69</td><td>0.23</td></tr>
</table>
```

The baseline report is committed after the first successful run on `main`. Subsequent PRs are compared against it.

## Deliverables Summary
- Created `evaluation/` directory with subfolders and files as above.  
- Defined JSON schema for question datasets.  
- Implemented pure‑Python metric functions.  
- Built orchestrator (`benchmark.py`) that queries the live API, computes metrics, and generates HTML/JSON reports.  
- Provided retrieval‑only mode via `retrieval_eval.py`.  
- Outlined unit/integration tests and CI gate.  

No modifications to the production RAG code are required for Phase 0; this is purely an observability/monitoring addition that enables data‑driven decisions for Phase 1 and beyond.
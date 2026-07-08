# PHASE0_SYSTEM_DESIGN.md

## System Overview
The Phase 0 evaluation framework is a self‑contained observability layer that measures retrieval and generation quality without modifying production RAG code. It consists of:

- **Dataset Layer**: JSON files under `evaluation/datasets/` conforming to a unified schema.
- **Metric Engine**: Pure‑Python functions in `evaluation/metrics.py` (Recall@K, MRR, nDCG, MAP, citation accuracy, grounding accuracy, hallucination rate).
- **Orchestrator**: `evaluation/benchmark.py` (async HTTP client) that loads datasets, calls the live `/query` endpoint, computes metrics, aggregates results, and generates HTML/JSON reports.
- **Retrieval‑Only Mode**: `evaluation/retrieval_eval.py` bypasses generation and directly imports `HybridRetriever` for fast iteration.
- **Reporting**: Timestamped HTML reports (`evaluation/reports/YYYY-MM-DD-HHMM.html`) containing tables, confidence intervals, and per‑domain breakdowns; a `baseline.json` for CI regression checks.
- **CI Gate**: GitHub Action (`.github/workflows/eval.yml`) that runs the benchmark in CI mode and fails on > 2 % absolute metric regression versus the stored baseline.

### Component Responsibilities
| Component | Responsibility |
|-----------|----------------|
| `metrics.py` | Provides pure functions; no external dependencies; easy to unit‑test. |
| `benchmark.py` | Handles dataset loading, HTTP requests, metric aggregation, report generation, CI regression logic. |
| `retrieval_eval.py` | Thin wrapper that calls `_retrieve_only()` using `HybridRetriever` to isolate retrieval quality. |
| Dataset JSONs | Source of truth for ground‑truth answers; version‑controlled; expandable per domain. |
| Report Generator | Embeds matplotlib charts as base64; produces human‑readable HTML and machine‑readable JSON summary. |
| CI Workflow | Triggers on PRs; compares current run to `baseline.json`; blocks merges if regression > 2 %. |

### Data Flow
```
datasets/*.json  -->  benchmark.py (load)
                       |
                       v
             HTTP POST /query  -->  FastAPI backend
                       |
                       v
          JSON response (answer, results, citations)  -->  benchmark.py
                       |
                       v
          Extracted retrieved IDs + gold IDs  -->  metrics.py
                       |
                       v
          Aggregated metrics  -->  report generator
                       |
                       v
          HTML report + JSON summary  -->  evaluation/reports/
                       |
                       v
          (CI) baseline.json comparison  -->  pass/fail
```

### Extensibility Points
- Adding a new metric: implement a pure function in `metrics.py` and import it in `benchmark.py`/`retrieval_eval.py`.
- New dataset domain: drop a JSON file into `evaluation/datasets/` following the schema.
- Alternative retrieval mode: modify `_retrieve_only()` to call a different retriever class.
- Custom reporting: extend the HTML template or add extra sections in `benchmark.py`.

### Assumptions & Constraints
- The RAG API is reachable at the URL defined in `.env` (default `http://localhost:8000`).
- The `/query` endpoint returns JSON with fields `answer`, `results` (list of `{document_id, score}`), and optional `citations`.
- For retrieval‑only mode, the `HybridRetriever` class is importable from `app.retrieval.hybrid.hybrid_retriever`.
- Metrics assume binary relevance (a document is either relevant or not) based on `gold_doc_ids`.
- Confidence intervals are computed via bootstrap (1000 resamples) for robustness.
- CI regression threshold is configurable via environment variable `REGRESSION_THRESHOLD` (default 0.02).

### Security & Privacy
- No production data is exported; only question text and metadata are sent to the API.
- API keys (if any) are loaded from `.env` and never committed.
- Reports contain only aggregated metrics; no raw user data is stored.

### Performance Considerations
- The benchmark is designed for offline use; concurrency is limited to avoid overwhelming the dev API.
- HTTP client includes retry logic with exponential back‑off.
- Report generation is lightweight; HTML size scales linearly with number of questions.
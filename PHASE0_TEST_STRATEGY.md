# PHASE0_TEST_STRATEGY.md

## Overview
A comprehensive testing strategy ensures that the evaluation framework (Phase 0) is reliable, maintainable, and safe to use as a CI gate. The strategy covers unit tests, integration tests, contract tests, and regression‑test safeguards.

## 1. Unit Tests
**Goal**: Verify the correctness of individual, pure functions in isolation.

### Scope
- `evaluation/metrics.py` – all metric functions.
- Helper utilities in `benchmark.py` (e.g., bootstrap confidence interval, JSON loading).
- Any pure functions extracted from `retrieval_eval.py`.

### Guidelines
- Use `pytest` as the test runner.
- Place test files under `tests/` mirroring the source layout:
  - `tests/test_metrics.py`
  - `tests/test_benchmark_utils.py`
- Aim for ≥ 90 % line coverage on the modules under test.
- Use property‑based testing (via `hypothesis`) for metrics where appropriate (e.g., ensuring `recall_at_k` is monotonic in `k`).
- Mock external dependencies (e.g., `httpx.AsyncClient`) using `pytest‑asyncio` and `asynctest` or `unittest.mock.IsolatedAsyncioTestCase`.

### Example Test Cases (metrics)
| Function | Input | Expected Output |
|----------|-------|-----------------|
| `recall_at_k` | retrieved=[“a”, “b”, “c”], gold={"a","c"}, k=2 | 0.5 |
| `mean_reciprocal_rank` | retrieved=[“x”, “y”, “z”], gold={"z"} | 1/3 |
| `ndcg_at_k` | retrieved=[“a”, “b”], gold={"a"}, k=2 | ~0.6309 |
| `mean_average_precision` | retrieved=[“a”, “b”, “c”], gold={"a","c"} | (1 + 2/3)/2 = 0.8333 |
| `citation_accuracy` | cited=["a","b"], gold={"a","c"} | 0.5 |
| Edge case empty gold | any retrieved, gold=set(), k=5 | 0.0 |
| Edge case empty retrieved | retrieved=[], gold={"a"}, k=5 | 0.0 |

## 2. Integration Tests
**Goal**: Verify that the end‑to‑end evaluation pipeline works with a real (or mocked) backend.

### Scope
- `benchmark.py` full run against a locally running FastAPI app (docker‑compose) or a mocked HTTP server.
- `retrieval_eval.py` direct retrieval using the actual `HybridRetriever` against a dev Qdrant instance.

### Approach
- Use `docker compose` to spin up a minimal environment (Postgres, Qdrant, Redis, Temporal, FastAPI) using the existing `docker-compose.yml`.
- Load a **small** fixture dataset (e.g., 5 questions) into `evaluation/datasets/test_fixture.json`.
- Run the benchmark with `API_BASE_URL` pointing to the local service.
- Assert that:
  - The script completes without error.
  - An HTML report is generated in `evaluation/reports/`.
  - The JSON summary contains expected keys and numeric values within plausible ranges (e.g., recall between 0 and 1).
- For retrieval‑only mode, assert that the retrieved IDs list length equals the requested top‑k and that scores are non‑increasing.

### Frequency
- Run on every pull request (CI) as part of the evaluation job (already pulls up the stack via the workflow).
- Additionally, a nightly job can run a larger subset (~50 questions) to catch performance regressions.

## 3. Contract Tests (API Contract)
**Goal**: Ensure that the contract between the evaluation benchmarks and the RAG API remains stable.

### Scope
- The `/query` endpoint request/response schema.

### Approach
- Use `pact` or `schemathesis` to generate contract tests from the OpenAPI spec (if available) or manually define expected fields.
- Verify that the response contains:
  - `answer` (string)
  - `results` (list of objects with `document_id` (string) and `score` (number))
  - Optional `citations` (list of objects with `document_id` and optional text positions)
- If the contract fails, the CI job should fail, alerting API developers to a breaking change.

## 4. Regression‑Test Safeguards
**Goal**: Prevent the evaluation framework itself from introducing false positives/negatives.

### Baseline Validity Tests
- When a new baseline is generated (manual step), run a validation script that:
  - Checks that all required metrics are present.
  - Ensures confidence intervals are well‑formed (`low ≤ mean ≤ high`).
  - Confirms that no metric is outside [0,1] (except latency) and that latency is non‑negative.
- If validation fails, reject the baseline commit.

### Golden‑Metric Tests
- Keep a small set of “golden” query‑result pairs (cached HTTP responses) that represent known good and known bad outputs.
- Run the benchmark against these cached responses (by monkeypatching the HTTP client) and assert that metric values match pre‑computed expectations within a small tolerance (e.g., 1e‑4).
- This guards against silent changes in metric calculation logic.

## 5. Performance & Load Testing (Optional)
**Goal**: Ensure the evaluation framework does not become a bottleneck in CI.

- Measure the end‑to‑end time of the benchmark on a medium dataset (≈200 questions) with concurrent requests limited to 5.
- Assert that total runtime stays under a configurable threshold (e.g., 180 seconds).
- Add as a performance job in CI that runs nightly.

## 6. Test Data Management
- **Fixtures**: Store minimal JSON fixtures under `tests/fixtures/`.
- **Golden Responses**: Store cached API responses under `tests/fixtures/api_responses/` (committed only if non‑sensitive; otherwise, generate on the fly and git‑ignore).
- Avoid committing large datasets; use generation scripts to produce them on demand.

## 7. Test Execution in CI
The existing GitHub Action (`.github/workflows/eval.yml`) already runs the benchmark in CI mode. To incorporate unit and integration tests, extend the workflow:

```yaml
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install dependencies
        run: |
          pip install -r backend/requirements.txt
          pip install pytest pytest-asyncio httpx python-dotenv
      - name: Run unit tests
        run: pytest tests/ -v
  eval:
    needs: test
    runs-on: ubuntu-latest
    steps:
      # ... existing steps ...
```

## 8. Maintenance Guidelines
- When adding a new metric, add corresponding unit tests first (TDD).
- When modifying the benchmark’s HTTP logic, update contract tests.
- Periodically (e.g., quarterly) regenerate fixture data from a sanitized snapshot of production to keep tests realistic.
- Keep test runtime < 2 minutes for unit + integration suite to maintain fast developer feedback.

---
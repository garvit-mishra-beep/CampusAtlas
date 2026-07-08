# PHASE0_EXECUTION_PLAN.md

## Execution Plan Overview
This document translates the Phase 0 design into a concrete, time‑boxed plan that a single developer (or small team) can follow to deliver the evaluation framework, establish a baseline, and enable the CI gate. The plan assumes a 2‑week sprint (10 working days) but can be stretched or compressed as needed.

## Work Breakdown Structure (WBS)

| ID | Task | Description | Estimated Effort | Dependencies |
|----|------|-------------|------------------|--------------|
| 1 | **Project Setup** | Create `evaluation/` directory, initialize Git LFS for JSON datasets, add `requirements.txt` additions (httpx, numpy, python-dotenv). | 0.5 day | – |
| 2 | **Metric Library** | Implement `metrics.py` with all core and generation‑aware metrics; add type hints and docstrings. | 1.5 days | 1 |
| 3 | **Unit Tests – Metrics** | Write pytest suite for `metrics.py` (edge cases, property‑based tests). | 1 day | 2 |
| 4 | **Benchmark Scaffold** | Create `benchmark.py` skeleton: argument parsing, `.env` loading, dataset loader stub. | 0.5 day | 1 |
| 5 | **Dataset Loader** | Implement JSON loading with schema validation (using `pydantic` or plain dict + jsonschema). | 0.5 day | 4 |
| 6 | **HTTP Client & Retry** | Implement async `httpx.AsyncClient` with timeout, retry with back‑off, and response parsing. | 0.5 day | 4 |
| 7 | **Metric Aggregation** | Add per‑query metric computation, aggregation of means, bootstrap confidence interval function. | 1 day | 2,4,5,6 |
| 8 | **Report Generation** | HTML report generator (use string templates + matplotlib for base64 charts); JSON summary writer. | 1 day | 7 |
| 9 | **CI Mode & Regression Check** | Implement baseline loading, regression logic, exit‑code handling. | 0.5 day | 7,8 |
| 10 | **Retrieval‑Only Mode** | Create `retrieval_eval.py` that imports `HybridRetriever`, computes retrieval metrics only. | 0.5 day | 2 |
| 11 | **Dataset Engineering** | Populate at least one domain file (e.g., `admissions.json`) with 20‑30 questions following the schema; run internal review. | 1 day | 5 |
| 12 | **Integration Test – Local Stack** | Write a script that brings up `docker compose`, loads a tiny fixture, runs benchmark, checks outputs. | 1 day | 4,5,6,7,8,9,10 |
| 13 | **Unit Tests – Benchmark** | Test dataset loader, HTTP client mock, aggregation, report generation (using `respx` or `aioresponses`). | 1 day | 4,5,6,7,8,9 |
| 14 | **Documentation** | Update `README.md` with usage instructions; create `docs/evaluation.md` referencing this folder. | 0.5 day | – |
| 15 | **Baseline Creation (Manual)** | Run benchmark on `main` (with stable services), review output, commit `baseline.json`. | 0.5 day (manual) | 1‑14 |
| 16 | **CI Workflow** | Add `.github/workflows/eval.yml` that runs benchmark in CI mode; ensure it fails on regression. | 0.5 day | 9,15 |
| 17 | **Review & Refinement** | Team review of all code, address feedback, improve error handling, add logging. | 1 day | – |
| 18 | **Final Verification** | Run full pipeline on a fresh clone, ensure baseline passes, and a purposefully degraded run fails CI. | 0.5 day | 15,16 |

**Total Estimated Effort**: ~13.5 days (allows ~1.5 days buffer for unforeseen issues).

## Detailed Daily Plan (10‑Day Horizon)

| Day | Goal |
|-----|------|
| **Day 1** | Set up repo structure, add dependencies, create `metrics.py` skeleton. |
| **Day 2** | Finish metric implementations, begin unit tests for metrics. |
| **Day 3** | Complete metric unit tests; scaffolding for `benchmark.py` and dataset loader. |
| **Day 4** | Implement dataset loader with validation; start HTTP client/retry logic. |
| **Day 5** | Finish HTTP client; implement metric aggregation and bootstrap CI. |
| **Day 6** | Add report generation (HTML + JSON); produce first draft of report. |
| **Day 7** | Implement CI regression check and baseline load/save logic. |
| **Day 8** | Build retrieval‑only mode (`retrieval_eval.py`). |
| **Day 9** | Populate first dataset file (`admissions.json`) with 20‑30 reviewed questions. |
| **Day 10** | Integration test with Docker‑Compose; write unit tests for benchmark components; prepare documentation. |
| **Day 11** *(optional buffer)* | Review, fix bugs, improve logging. |
| **Day 12** *(optional buffer)* | Final baseline creation on `main` and CI workflow addition. |

*Note:* Days 11‑12 serve as contingency; if the team is ahead, they can start on stretch goals (e.g., adding more dataset files, implementing per‑domain breakdown charts).

## Milestones & Deliverables

| Milestone | Target Completion | Deliverable |
|-----------|-------------------|------------|
| **M1 – Foundations** | End of Day 2 | `metrics.py` implemented & unit‑tested. |
| **M2 – Benchmark Core** | End of Day 5 | Functional `benchmark.py` (data load, HTTP, metric aggregation) producing JSON summary. |
| **M3 – Reporting & Regression** | End of Day 7 | HTML report generator; CI regression check functional. |
| **M4 – Retrieval‑Only Mode** | End of Day 8 | `retrieval_eval.py` usable for fast iteration. |
| **M5 – First Dataset** | End of Day 9 | `evaluation/datasets/admissions.json` with ≥20 vetted questions. |
| **M6 – End‑to‑End Verification** | End of Day 12 | Successful baseline run on `main`; CI pipeline ready and able to catch regressions. |
| **M7 – Documentation** | End of Day 12 | Updated README and optional docs/Evaluation guide. |

## Risk Management

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Dependency version conflicts (e.g., `numpy` vs. other libs) | Medium | Medium | Pin versions in `requirements.txt`; use virtualenv/`pipenv`; test in CI. |
| Docker compose services fail to start in CI (network timeouts) | Medium | High | Add healthchecks and retry loops; include troubleshooting steps in docs. |
| Baseline creation delayed due to unstable dev environment | Low | High | Encourage use of a dedicated stable baseline branch; allow manual baseline upload as artifact. |
| Underestimating effort for dataset creation | Medium | Medium | Time‑box dataset work; reuse existing `golden_set.json` as a starting point; involve SME for review. |
| Regression threshold too strict causing frequent false failures | Low | Medium | Start with 2 % threshold; adjust after الأولية baseline based on observed variance. |

## Communication & Reporting
- **Daily Stand‑up (15 min)**: Quick sync on progress, blockers.
- **Mid‑Sprint Review (Day 5)**: Demo of benchmark core + report generation.
- **Pre‑Merge Review**: Ensure all unit & integration tests pass, documentation updated.
- **Post‑Merge**: Announce availability of evaluation baseline and CI gate to the wider team.

## Definition of Done (DoD) for Phase 0
- [ ] All source files (`metrics.py`, `benchmark.py`, `retrieval_eval.py`) have ≥ 80 % line coverage via unit tests.
- [ ] All tests (unit + integration) pass in CI on both `push` to feature branches and `pull_request` against `main`.
- [ ] The evaluation framework can be run locally with `python -m evaluation.benchmark` (non‑CI) and produces an HTML report.
- [ ] The CI gate (`eval.yml`) fails when a metric regresses beyond the defined threshold and passes when metrics are within tolerance.
- [ ] A baseline JSON file (`evaluation/reports/baseline.json`) exists, is version‑controlled, and has been validated (means within expected ranges, CIs reasonable).
- [ ] At least one domain dataset (`admissions.json`) follows the defined schema and contains ≥ 20 reviewed questions.
- [ ] Documentation (README and optional diagram) explains how to run the benchmarks, update the baseline, and interpret reports.
- [ ] No new linting or type‑checking errors introduced (run `ruff` and `mypy` as part of CI if configured).

Following this plan will deliver a robust, automated evaluation framework that can serve as a quality gate for all future improvements to the CampusAtlas RAG system.

---
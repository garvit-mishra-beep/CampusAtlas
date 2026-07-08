# PHASE0_REGRESSION_FRAMEWORK.md

## Regression Detection Objective
Provide a reliable, automated gate that prevents merges which cause a statistically significant degradation in retrieval or generation quality. The framework compares the metrics from a candidate run against an approved baseline and fails the CI job if any primary metric regresses beyond a configurable tolerance.

## Core Concepts
- **Baseline**: A set of metric values (means) captured from a known‑good run, stored as `evaluation/reports/baseline.json`.
- **Candidate**: Metrics produced by the current branch (typically from a PR build).
- **Regression**: A decrease in a metric (or increase for error‑type metrics like hallucination rate) that exceeds the allowed threshold.
- **Tolerance**: Maximum allowed absolute regression, expressed as a proportion (e.g., 0.02 for 2 %). Configurable via environment variable `REGRESSION_THRESHOLD`.
- **Statistical Significance** (optional): If baseline includes confidence intervals, a regression is flagged only when the candidate’s mean lies outside the baseline’s 95 % CI.

## Baseline Generation
1. Run the benchmark on the `main` branch (or a designated release) with `CI=false`.
2. The benchmark writes a JSON summary to `evaluation/reports/baseline.json`.
3. A maintainer reviews the report; if satisfactory, the file is committed to `main`.
4. The baseline is version‑controlled alongside the code.

### Baseline JSON Structure
```json
{
  "overall": {
    "recall_at_10": { "mean": 0.78, "ci_low": 0.75, "ci_high": 0.81 },
    "mrr": { "mean": 0.62, "ci_low": 0.59, "ci_high": 0.65 },
    "ndcg_at_10": { "mean": 0.71, "ci_low": 0.68, "ci_high": 0.74 },
    "map": { "mean": 0.55, "ci_low": 0.52, "ci_high": 0.58 },
    "citation_accuracy": { "mean": 0.81, "ci_low": 0.78, "ci_high": 0.84 },
    "grounding_accuracy": { "mean": 0.88, "ci_low": 0.85, "ci_high": 0.91 },
    "hallucination_rate": { "mean": 0.12, "ci_low": 0.09, "ci_high": 0.15 },
    "mean_latency_s": { "mean": 1.34, "ci_low": 1.20, "ci_high": 1.48 },
    "p95_latency_s": { "mean": 2.10, "ci_low": 1.80, "ci_high": 2.40 }
  },
  "per_dataset": {
    "admissions": { ...same structure as overall... },
    "attendance": { ... },
    ...
  }
}
```
- `mean` is the arithmetic mean across queries.
- `ci_low` / `ci_high` are the lower/upper bounds of the 95 % bootstrap confidence interval.
- When CI data is unavailable (e.g., early baseline), the fields may be omitted; the regression check then relies solely on mean comparison.

## Regression Check Algorithm (in `benchmark.py` when `CI=true`)
1. Load `baseline.json` from the repository (relative path `evaluation/reports/baseline.json`).
2. For each metric path (e.g., `overall.recall_at_10.mean`, `per_dataset.admissions.mrr.mean`):
   - Retrieve candidate mean `m_c`.
   - Retrieve baseline mean `m_b`.
   - Compute delta = `m_b - m_c` for metrics where **higher is better** (recall, MRR, nDCG, MAP, citation accuracy, grounding accuracy).
   - For metrics where **lower is better** (hallucination rate, latency), compute delta = `m_c - m_b`.
   - If `delta > THRESHOLD` (absolute), flag as regression.
   - (Optional) If confidence intervals exist and `m_c` lies outside `[ci_low, ci_high]`, also flag as regression (more conservative).
3. Collect all failing metrics.
4. If any failures:
   - Print a detailed table showing baseline, candidate, delta, and threshold.
   - Exit with non‑zero status code (CI failure).
5. If no failures:
   - Print “All metrics within tolerance.”
   - Exit with code 0 (CI success).

## Configuration
| Variable | Description | Default |
|----------|-------------|---------|
| `REGRESSION_THRESHOLD` | Maximum allowed absolute regression (e.g., 0.02 = 2 %) | `0.02` |
| `BASELINE_PATH` | Path to baseline JSON relative to repo root | `evaluation/reports/baseline.json` |
| `CI` | When set to any non‑empty string, enables regression check | unset (off) |
| `REGRESSION_USE_CI` | If `true`, also require candidate mean to be within baseline 95 % CI | `false` |

## Example Failure Output
```
REGRESSION CHECK FAILED
Metric                 Baseline   Candidate   Δ (baseline‑candidate)   Threshold   Status
overall.recall_at_10   0.78       0.73        0.05                     0.02        FAIL (exceeds threshold)
overall.hallucination  0.12       0.18       -0.06                     0.02        FAIL (exceeds threshold)
```
The CI job will be marked red, preventing merge until the regression is investigated and resolved.

## Updating the Baseline
After a deliberate improvement (e.g., a new retrieval model) has been reviewed and approved:
1. Run the benchmark on `main` with `CI=false`.
2. Verify the new metrics are satisfactory.
3. Replace `evaluation/reports/baseline.json` with the newly generated file.
4. Commit and push; the updated baseline becomes the new reference for future PRs.

## Safety Nets
- The baseline file is **never** overwritten automatically by CI; only a manual step updates it.
- If `baseline.json` is missing, the regression check fails loudly, prompting baseline creation.
- The framework tolerates missing per‑dataset entries; it simply skips those checks.
- All calculations are performed in Python with double‑precision floats; rounding to 4 decimal places for display only.

## Integration with CI (GitHub Actions)
File: `.github/workflows/eval.yml`
```yaml
name: Evaluation Gate
on:
  pull_request:
    branches: [main]
jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r backend/requirements.txt
          pip install httpx python-dotenv numpy
      - name: Run benchmark (CI mode)
        env:
          CI: "true"
          REGRESSION_THRESHOLD: "0.02"
        run: |
          cd evaluation
          python benchmark.py
```
The job will fail if any metric regresses beyond the threshold, thus enforcing quality gates.

---
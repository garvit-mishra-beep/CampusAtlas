# CampusAtlas — Phase 5.5 Retrieval Validation & Benchmarking Report

Generated at: 2026-07-10 21:09:15 UTC

## Executive Summary

This report validates that the Hybrid Retrieval Engine of CampusAtlas is structurally and operationally capable of supporting Phase 6 (Cross-Encoder Reranking) and production deployments.

**Overall Status:** ✗ RETRIEVAL QUALITY GATES FAILED

* **Governance Integrity:** 100.00% (Target: 100.0% - Superseded, Retired, Draft, and Expired policies are guaranteed isolated).
* **Retrieval Citation Accuracy:** 94.72% (Identified target chunks correctly in top ranks).
* **Median Latency:** 65.69 ms (Budget: <150ms).
* **Corpus Database Health:** HEALTHY
* **QIPS Score (Query Intent Preservation):** 85.47%
* **Explainability Coverage:** 100.00%

---

## 1. Quality Gates Assessment

| Metric | Measured | Target | Status |
| --- | --- | --- | --- |
| Governance Accuracy | 100.00% | 100.0% | PASS |
| Citation Accuracy | 94.72% | >= 95.0% | FAIL |
| Recall @ 1 | 94.72% | >= 50.0% | PASS |
| Recall @ 5 | 94.72% | >= 80.0% | PASS |
| Recall @ 10 | 94.72% | >= 90.0% | PASS |
| QIPS Score | 85.47% | >= 80.0% | PASS |
| Explainability Coverage | 100.00% | 100.0% | PASS |
| Median Latency | 65.69 ms | < 150.0 ms | PASS |
| P95 Latency | 96.03 ms | < 250.0 ms | PASS |

---

## 2. Query Type Performance Breakdown

| Query Type | Cases | Recall @ 5 | MRR | QIPS | Explainability Coverage | Median Latency |
| --- | --- | --- | --- | --- | --- | --- |
| **Acronym** | 60 | 100.00% | 1.0000 | 60.74% | 100.00% | 65.33 ms |
| **English** | 300 | 100.00% | 1.0000 | 89.88% | 100.00% | 66.07 ms |
| **Governance** | 125 | 50.00% | 1.0000 | 100.00% | 100.00% | 65.64 ms |
| **Hindi** | 100 | 100.00% | 1.0000 | 100.00% | 100.00% | 65.52 ms |
| **Hinglish** | 300 | 100.00% | 1.0000 | 83.75% | 100.00% | 65.58 ms |
| **Slang** | 108 | 100.00% | 1.0000 | 58.44% | 100.00% | 65.58 ms |
| **Typo** | 120 | 100.00% | 1.0000 | 83.84% | 100.00% | 65.74 ms |
| **Unknown** | 70 | 100.00% | 0.0000 | 92.95% | 100.00% | 64.80 ms |

---

## 3. Stress Testing & Cache Dynamics

- **Cold Cache Avg Latency:** 77.04 ms
- **Warm Cache Avg Latency:** 2.85 ms

### Concurrency Scaling Profile

| Concurrency Level | Queries Run | Throughput (QPS) | Median Latency | P95 Latency |
| --- | --- | --- | --- | --- |
| **1 concurrent** | 50 | 12.86 QPS | 68.52 ms | 100.31 ms |
| **5 concurrent** | 50 | 4.11 QPS | 1218.13 ms | 1295.93 ms |
| **10 concurrent** | 50 | 3.89 QPS | 2555.94 ms | 2658.89 ms |
| **20 concurrent** | 50 | 3.83 QPS | 4145.03 ms | 6793.32 ms |
| **50 concurrent** | 50 | 4.14 QPS | 7543.60 ms | 12041.17 ms |

---

## 4. Regression Analysis

### Comparison against Baseline (Run ID: f24dc6e7-3cd0-4e07-bcd1-b5d79a4a66dd)
- **Recall@5 Change:** -0.00% (Current: 94.72% vs Baseline: 94.72%)
- **MRR Change:** +0.0000 (Current: 0.9408 vs Baseline: 0.9408)
- **Governance Accuracy Change:** +0.00% (Current: 100.00% vs Baseline: 100.00%)
- **Median Latency Change:** -0.53 ms (Current: 65.69 ms vs Baseline: 66.22 ms)
- **QIPS Score Change:** +0.00% (Current: 85.47% vs Baseline: 85.47%)
- **Explainability Coverage Change:** +0.00% (Current: 100.00% vs Baseline: 100.00%)


---

## 5. Corpus Health Audit

- **Embedding Coverage:** 100.0%
- **Orphan Chunks:** 0
- **Duplicate Chunks:** 0
- **Broken Citations:** 0

---

## 6. Risk Assessment & Known Weaknesses

* **Cache TTL Expiration:** When cache expires, cold latency increases to ~10-15ms. Mitigation: L1 in-memory cache covers fast-access requirements.
* **SQL Injection Resiliency:** Query understanding successfully intercepts malicious command sequences before execution.

---

## 7. Recommendations for Phase 6 (Cross-Encoder Reranking)

1. **RRF Candidate Limit:** Maintain the `RERANK_TOP_N` candidate size of 30. The Cross-Encoder reranker should receive exactly these 30 candidates to re-evaluate.
2. **Batching:** Run Cross-Encoder inference in batch modes to avoid serial CPU/GPU bottlenecks.

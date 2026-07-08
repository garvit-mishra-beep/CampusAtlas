# Risk Assessment

This document identifies the primary risks associated with the implementation of the evaluation framework (Phase 0) and the replacement of the sparse retriever with a Redis‑backed BM25 index (Phase 1). For each risk we provide:

* **Likelihood** – Low / Medium / High (based on the team’s familiarity, dependency complexity, and historical incident data).
* **Impact** – Low / Medium / High (effect on project schedule, system correctness, or production SLAs if the risk materialises).
* **Mitigation** – concrete actions to reduce likelihood or impact.
* **Owner** – the role primarily responsible for carrying out the mitigation.

| ID | Risk Description | Likelihood | Impact | Risk Score (L×I) | Mitigation | Owner |
|----|------------------|------------|--------|------------------|------------|-------|
| R01 | **Redis memory exhaustion** – The BM25 index may grow beyond the available RAM if the corpus becomes large or if the key design is inefficient. | Medium | High (service downtime, eviction of other keys) | 6 | • Monitor `used_memory` via Redis INFO and set alerts at 70 % of maxmemory.<br>• Enable `maxmemory` with `allkeys-lru` eviction as a safety net.<br>• Plan horizontal sharding (Redis Cluster) early; document sharding key (e.g., hash of doc_id).<br>• Perform a sizing exercise using a representative sample of the corpus before go‑live. | DevOps / Platform Engineer |
| R02 | **Incorrect BM25 scoring** – Mistakes in tokenization, IDF computation, or formula implementation could lead to irrelevant rankings, hurting Recall/MRR. | Medium | Medium (degraded retrieval quality, possible rollback) | 4 | • Use the exact same tokenization (lowercase + whitespace split) for both indexing and querying; centralise this logic in a shared utility.<br>• Write unit tests that compare the RedisBM25 scores against a pure‑Python BM25 reference implementation on a random subset of the corpus.<br>• Include a property‑based test (e.g., using hypothesis) to ensure symmetry and monotonicity. | ML / Backend Engineer |
| R03 | **Metadata filtering not functional (MVP post‑filter only)** – The MVP intends to apply filters after scoring via a post‑check, which could be inefficient and make filtered queries slower than expected. | Medium | Medium (increased latency for filtered queries, missed SLA) | 4 | • Clearly document the limitation in the ADR and the rollout notes.<br>• Track the issue in the backlog for the next iteration (implement per‑field Redis sets or sorted sets).<br>• Add a benchmark that measures latency with and without filters to detect regressions early. | Backend Engineer |
| R04 | **Inconsistent IDs between dense and sparse indices** – If the document identifier used for the Qdrant point and the Redis BM25 entry differ, the hybrid fusion will score mismatched entities, causing nonsense results. | Low | High (incorrect fusion, potentially silent degradation) | 3 | • In `upsert_vectors_activity.py`, capture the UUID list `ids` generated for Qdrant points and reuse the exact same IDs when calling `SparseRetriever.add_document`.<br>• Add an integration test that asserts that the set of IDs present in Qdrant (`client.scroll(...)`) matches the set of keys in Redis (`SCAN` pattern `doc_meta:*`).<br>• Log a warning on startup if the two sets diverge beyond a small threshold. | Backend Engineer |
| R05 | **Deployment oversight – forgetting to update the ingestion activity** – If the new `SparseRetriever.add_document` call is omitted, the BM25 index will never be updated, causing the index to become stale and retrieval quality to decay over time. | Low | Medium (silent degradation over time, discovered only in later evaluations) | 3 | • Add a CI step that greps the activity file for the string `SparseRetriever.add_document` and fails the build if absent.<br>• Include a short smoke test in the integration test suite that ingests a document and then queries for a term known only in that document; verify it is retrieved. | DevOps / CI Engineer |
| R06 | **Backfill script fails or is incomplete** – The one‑off script that populates the Redis index from existing Qdrant data could encounter errors (network, malformed payloads) leaving the index partially populated. | Low | Medium (missing data → lower recall) | 3 | • Make the script idempotent: it can be safely re‑run; it should skip already‑indexed documents by checking existence of the `doc_meta` key.<br>• Add resumable checkpoints (store last processed offset) and logging of progress.<br>• Run the script against a copy/staging of Qdrant first, validate counts, then run against production. | Data Engineer / Backend Engineer |
| R07 | **Evaluation framework produces false regressions** – A bug in `benchmark.py` or `metrics.py` could cause the CI gate to fail incorrectly, blocking legitimate merges. | Medium | Low (developer frustration, delayed merges) | 3 |• Unit‑test the metric functions with known inputs.<br>•• Run the benchmark against a *static* dummy API that returns canned results; verify the output matches expectations.<br>• Include a `--dry-run` flag that prints the computed metrics without exiting. | QA / Test Engineer |
| R08 | **Redis instance becomes a single point of failure** – If the only Redis node goes down, both sparse retrieval and any other services depending on Redis (caching, sessions) are impacted. | Low | High (widespread outage) | 3 | • Deploy Redis with at least one replica (master‑replica) and enable automatic failover (Redis Sentinel) or use a managed Redis service with HA.<br>• Ensure the application uses a Redis client with retry logic and connection pooling.<br>• Document failover procedures in the run‑book. | DevOps / Platform Engineer |
| R09 | **Accidental data loss during rollback** – Rolling back the code while leaving the Redis index intact could cause confusion if the old code is later re‑deployed and expects the index to be absent (unlikely, as the old code ignores Redis). | Low | Low | 1 | • Clearly state in the rollback plan that the Redis index can be left in place; it is harmless to the old code.<br>• If space reclamation is desired, provide a `redis-cli` command to delete keys matching the prefix. | DevOps |
| R10 | **Parameter tuning (k1, b) not optimized for the university corpus** – The default BM25 parameters (k1=1.5, b=0.75) may not be ideal for the specific language of policies/syllabi. | Medium | Low (small potential ranking improvement missed) | 2 | • After the system is stable, run a quick grid‑search over k1∈[1.2,2.0] and b∈[0.5,0.85] using the evaluation benchmark; pick the combination that maximises Recall@10 or MRR.<br>• Record the chosen values in the ADR or config for future reference. | ML Engineer |

### Overall Risk Priority

Sorting by **Risk Score (Likelihood × Impact)** descending:

1. **R01** – Redis memory exhaustion (Score 6)  
2. **R02** – Incorrect BM25 scoring (Score 4)  
3. **R03** – Metadata filtering limitation (Score 4)  
4. **R04** – ID inconsistency (Score 3)  
5. **R05** – Deployment oversight (Score 3)  
6. **R06** – Backfill script problems (Score 3)  
7. **R07** – Evaluation framework bugs (Score 3)  
8. **R08** – Redis SPOF (Score 3)  
9. **R09** – Rollback data loss (Score 1)  
10. **R10** – Suboptimal BM25 parameters (Score 2)

The top three risks (R01, R02, R03) jointly account for the majority of the projected risk exposure. Mitigations for these are well understood and can be implemented early in the sprint (monitoring, unit tests, documentation). Addressing them reduces the overall project risk profile to manageable levels, allowing the team to focus on delivering the core functionality with confidence.

---
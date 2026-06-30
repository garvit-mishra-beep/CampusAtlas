# SLM System Evaluation Framework (EVALUATION.md)

This document defines the evaluation methodology, quantitative metrics, and testing procedures used to validate the quality of the Student Learning Machine (SLM) retrieval-augmented generation (RAG) pipeline.

---

## 1. Metric Specifications & Math Formulas

### A. Retrieval Quality Metrics
These metrics measure Qdrant's capacity to locate relevant context chunks.

* **Hit Rate @ K**:
  $$\text{Hit Rate @ K} = \frac{\text{Queries with at least 1 relevant chunk in top K}}{\text{Total Evaluation Queries}}$$
  * *Production Target*: **Hit Rate @ 5 >= 92%**
* **Mean Reciprocal Rank (MRR)**:
  $$\text{MRR} = \frac{1}{|Q|} \sum_{i=1}^{|Q|} \frac{1}{\text{rank}_i}$$
  * where $\text{rank}_i$ is the position of the first ground-truth document chunk.
  * *Production Target*: **MRR >= 0.75**

### B. Citation Accuracy Metrics
These metrics verify that generative citations align correctly with source materials.

* **Citation Coverage**:
  $$\text{Citation Coverage} = \frac{\text{Number of statements with valid inline citations}}{\text{Total statements generated}}$$
  * *Production Target*: **>= 90%** (for answers containing claims)
* **Citation Grounding (Accuracy)**:
  $$\text{Citation Grounding} = \frac{\text{Citations where cited page/section supports statement}}{\text{Total citations generated}}$$
  * *Production Target*: **100%** (Safety Critical)

### C. Grounding & Hallucination Metrics
These metrics measure system adherence to the **Golden Rule**.

* **Strict Grounding Rate**:
  $$\text{Strict Grounding Rate} = \frac{\text{Responses with 0 ungrounded claims}}{\text{Total responses generated}}$$
  * *Production Target*: **100%**
* **False Grounding Rate**:
  $$\text{False Grounding Rate} = \frac{\text{Generated claims that fail sentence-level entailment}}{\text{Total claims generated}}$$
  * *Production Target*: **0%**
* **Golden Rule Trigger rate**:
  $$\text{Golden Rule Trigger} = \frac{\text{Queries returning 'Information not found...' when ungrounded}}{\text{Total ungrounded queries tested}}$$
  * *Production Target*: **100%**

### D. System Latency Metrics
These metrics track user experience performance parameters.

* **Time to First Token (TTFT)**: Latency in milliseconds before the API starts streaming tokens.
  * *Production Target*: **TTFT <= 1,200ms (p95)**
* **End-to-End Latency (E2E)**: Total time from HTTP request submission to final stream completion.
  * *Production Target*: **E2E <= 5.0s (p95)**

---

## 2. Evaluation Tooling & Benchmarks

1. **Evaluation Runner Engine (Custom)**:
   A python execution harness in `backend/scripts/evaluate_rag.py` parses the gold-standard dataset, executes parallel pipeline runs against Qdrant and the vLLM test containers, and checks output alignment.
2. **Entailment Classifier (BAAI/bge-reranker-v2-m3)**:
   The cross-encoder is utilized to audit the entailment scores of generated sentences against retrieved contexts in offline evaluation batches.

---

## 3. CI/CD Integration & Quality Gates
- **Trigger**: Every pull request modifying [PROMPTS.md](../03-engineering/PROMPTS.md) or indexing configurations.
- **Fail Boundary**:
  - Any regression in **Strict Grounding Rate** below **100%** fails the build.
  - Any drop in **Hit Rate @ 5** below **90%** blocks main branch merge.

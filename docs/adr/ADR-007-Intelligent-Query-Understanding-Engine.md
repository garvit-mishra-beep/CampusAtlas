# ADR-007: Intelligent Query Understanding Engine (IQUE)

**Status:** Accepted
**Related:** `06_IQUE_TDD.md`, `05_RAG_PIPELINE.md`, `02_TRD.md`

## Context

In Indian higher education environments, student queries are highly colloquial and multilingual (English, Hindi, Romanized Hindi, and mixed code-switched Hinglish). They contain local academic and administrative slang (e.g., *back*, *OD*, *proxy*, *recheck*) and institution-specific acronyms (e.g., *ERP*, *COE*, *HOD*). 

Official university regulatory documents, policies, and circulars, however, are written using formal terminology. Standard keyword search and naive dense embeddings fail to bridge this vocabulary mismatch. At the same time, using stochastically-driven LLMs for pre-retrieval query rewriting is highly risky. Stochastic rewriting can alter query meanings, hallucinate intent, bypass governance controls, or add unauthorized entity constraints, which violates the core CampusAtlas principle: **Trust Before Intelligence**.

## Decision

Implement the **Intelligent Query Understanding Engine (IQUE)** as a deterministic, pre-retrieval processing layer with the following constraints:
1. **Deterministic Pipeline:** Use deterministic normalization rules, local classification models, and manually-managed dictionaries. Reject stochastic LLM query rewriting in the core retrieval loop.
2. **Retrieval Integrity Priority:** Enforce a strict Retrieval Integrity Contract where meaning-preserving normalization is permitted, but semantic reinterpretation and extrapolation are strictly prohibited.
3. **Multi-Tenant isolation with Shared Fallbacks:** Keep dictionaries tenant-isolated to prevent vocabularies from bleeding across institutions, while merging them with a read-only global dictionary where tenant-specific terms override global ones.
4. **Retrieval Safety Validator:** Enforce a post-IQUE similarity check. If the semantic similarity between the original query and the normalized query drops below a configurable threshold, reject the rewritten query and fallback to the original query.

## Alternatives Considered

* **Stochastic LLM Query Rewriting:** Using a generative model to rewrite queries before retrieval. 
  * **Rejected because:** Generative query rewrites cannot guarantee semantic drift constraints. A model might expand "exemption" to "penalty" or "relaxation" incorrectly, directly leading to false/hallucinated answers, bypassing the strict CampusAtlas trust standard.
* **Global Unified Dictionary:** Using a single shared vocabulary dictionary for all universities.
  * **Rejected because:** Slang and acronyms vary dramatically across institutions. For example, "COE" might refer to "Controller of Examinations" in one university, and "Center of Excellence" in another. A global dictionary would corrupt search precision.

## Consequences

* Retrieval recall and precision are improved without introducing stochastic hallucinations.
* Dictionaries must be managed per tenant with explicit version controls.
* A small latency budget ($<30\text{ms}$) must be allocated to the pre-retrieval pipeline.
* Administrators must review and approve dictionary entries via a human-in-the-loop workflow.
* Every query modification is trace-logged and auditable.

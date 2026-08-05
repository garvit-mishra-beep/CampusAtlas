# CampusAtlas — 06. Intelligent Query Understanding Engine (IQUE) Technical Design Document

**Companion docs:** `02_TRD.md` (requirements), `03_ARCHITECTURE.md` (architecture & component responsibilities), `04_DATABASE.md` (database schema), `05_RAG_PIPELINE.md` (RAG mechanics)

---

## Executive Summary

The **Intelligent Query Understanding Engine (IQUE)** is a pre-retrieval query processing layer for CampusAtlas. It is designed to bridge the semantic gap between how students naturally phrase questions and how official university documents are written. 

In Indian higher education institutions, student queries are characterized by multilingual code-switching, local academic and administrative slang, and regional acronyms. Naive vector search and keyword matching often fail to resolve these terms. IQUE provides a deterministic, auditable, and configurable preprocessing pipeline that aligns user queries with the official campus corpus before retrieval.

IQUE enforces strict **retrieval integrity** to protect the retrieval process from stochastic hallucinations or semantic shifts. It operates entirely as a pre-retrieval layer, with no generative capabilities.

### Design Constraints
* **IQUE is not an LLM:** It does not generate text, summarize documents, or engage in chat interactions.
* **IQUE is not a chatbot:** It does not store conversational states or respond directly to users.
* **IQUE is not retrieval:** It does not query the document database directly; it prepares the search query payload for the retrieval engine.
* **IQUE is not generation:** It does not synthesize final grounded answers; that responsibility remains with the downstream generation service.
* **Sole Purpose:** A deterministic query-understanding layer whose sole purpose is to maximize retrieval quality while preserving the user's original intent.

---

## 1. Retrieval Integrity Contract

This section defines the operational limits and permitted behaviors of IQUE. It serves as the legal and technical contract for the subsystem.

### 1.1 IQUE SHALL NOT
* **Change factual meaning:** Alter the core meaning of any query (e.g., mapping "exemption" to "mandatory requirement").
* **Infer intent:** Extrapolate user intent or fill in missing details that are not present in the input.
* **Rewrite policy:** Reinterpret administrative policies, regulations, or exceptions.
* **Add entities:** Inject departments, courses, or subjects that the user did not explicitly mention or imply via direct synonyms.
* **Remove negation:** Remove terms such as "not", "no", "except", or "non-", which modify the criteria or boundaries of a policy.
* **Bypass governance:** Alter document lifecycle statuses (e.g., bypassing `active`-only document filters).
* **Modify retrieval scores:** Interfere with the core cosine similarity or inner-product score calculations performed by the database.
* **Access external knowledge:** Query public internet databases, general search engines, or generic web APIs to translate or expand terms.

### 1.2 IQUE MAY
* **Correct spelling:** Resolve typographical errors against a pre-compiled index of valid campus terms.
* **Normalize slang:** Translate university slang to formal administrative equivalents.
* **Expand acronyms:** Substitute known acronyms (e.g., *ERP*, *COE*) with their fully expanded forms.
* **Normalize Unicode:** Standardize input strings using standard NFKC normalization.
* **Normalize punctuation:** Clean up double spaces, stray characters, and structural punctuation while preserving meaningful hyphens.
* **Expand approved synonyms:** Append verified synonyms based on the campus vocabulary mapping.

---

## 2. Architecture & Pipeline

IQUE sits directly between the FastAPI request boundary and the Hybrid Retrieval pipeline. It executes as a sequential pipeline of deterministic stages.

```
                         ┌─────────────────────────┐
                         │      Student Query      │
                         └────────────┬────────────┘
                                      │
                                      ▼
                         ┌─────────────────────────┐
                         │   Language Detection    │
                         └────────────┬────────────┘
                                      │
                                      ▼
                         ┌─────────────────────────┐
                         │  Query Classification   │
                         └────────────┬────────────┘
                                      │
                                      ▼
                         ┌─────────────────────────┐
                         │    Typo Correction      │
                         └────────────┬────────────┘
                                      │
                                      ▼
                         ┌─────────────────────────┐
                         │    Slang Resolution     │
                         └────────────┬────────────┘
                                      │
                                      ▼
                         ┌─────────────────────────┐
                         │    Acronym Expansion    │
                         └────────────┬────────────┘
                                      │
                                      ▼
                         ┌─────────────────────────┐
                         │   Vocabulary Mapping    │
                         └────────────┬────────────┘
                                      │
                                      ▼
                         ┌─────────────────────────┐
                         │   Query Normalization   │
                         └────────────┬────────────┘
                                      │
                                      ▼
                         ┌─────────────────────────┐
                         │ Intent & Entity Extr.   │
                         └────────────┬────────────┘
                                      │
                                      ▼
                         ┌─────────────────────────┐
                         │   Semantic Expansion    │
                         └────────────┬────────────┘
                                      │
                                      ▼
                         ┌─────────────────────────┐
                         │    Safety Validator     │
                         └────────────┬────────────┘
                                      │
                                      ▼
                         ┌─────────────────────────┐
                         │    Hybrid Retrieval     │
                         └─────────────────────────┘
```

---

## 3. Pipeline Stages & Decision Rules

Each module in the pipeline operates under strict decision rules based on output confidence scores.

### 3.1 Language Detection
* **Description:** Identifies the query language to load the correct processing dictionaries.
* **Classifications:**
  * `English` (Standard English queries).
  * `Hindi (Devanagari)` (Hindi text written in Devanagari script).
  * `Hindi (Roman)` (Hindi words written in the Roman alphabet).
  * `Hinglish` (Code-switched queries blending English and Hindi structure).
  * `Mixed` (Queries containing fragments of multiple distinct languages).
  * `Unknown` (Ambiguous queries or out-of-vocabulary inputs).
* **Confidence Thresholds:**
  * **Confidence $>0.95$ [Automatic]:** Proceed with the detected language profile. Load language-specific normalization and dictionaries.
  * **Confidence $0.75\text{–}0.95$ [Warn]:** Proceed with processing but log a telemetry warning (`IQUE_LANG_CONF_WARN`) to audit logs.
  * **Confidence $<0.75$ [Fallback]:** Fallback to default `English` processing. Log the query for continuous learning review.

### 3.2 Query Classification
* **Description:** Categorizes the query type before retrieval to assist routing and metadata tagging.
* **Classifications:**
  * `Administrative` (Inquiries regarding procedures, certificates, or office locations).
  * `Academic` (Inquiries about exams, syllabus, grades, or attendance rules).
  * `Greeting` (Non-informational greetings, e.g., "Hello", "Good morning").
  * `Unknown` (Queries that do not fit standard categories).
  * `Unsafe` (Queries containing toxic, abusive, or inappropriate language).
  * `Spam` (Repetitive strings or gibberish inputs).
* **Confidence Thresholds:**
  * **Confidence $>0.90$ [Automatic]:** Assign the category tag to downstream metadata routing filters.
  * **Confidence $0.70\text{–}0.90$ [Warn]:** Route with the category tag but attach an observability trace warning.
  * **Confidence $<0.70$ [Fallback]:** Fallback to `Unknown`. Do not apply category-specific metadata routing filters.

### 3.3 Typographical Error Correction
* **Description:** Identifies and corrects spelling and typographical errors.
* **Engine Architecture:**
  * **SymSpell:** Used for high-speed lookup of candidates within Edit Distance $\le 2$.
  * **BK-Tree:** Used for exact distance matching against the vocabulary index.
  * **Phonetic Matching:** Employs a custom double-metaphone algorithm tuned for Indian surnames and administrative terms (e.g., matching "Chatterji" to "Chatterjee").
* **Confidence Thresholds:**
  * **Confidence $>0.90$ [Automatic]:** Replace the typo with the corrected term.
  * **Confidence $0.70\text{–}0.90$ [Warn]:** Apply the correction, but log a warning flag (`IQUE_TYPO_WARN`) and preserve the original word in the expansion list.
  * **Confidence $<0.70$ [Fallback]:** Suppress correction. Keep the original word unmodified.

### 3.4 Slang Resolution
* **Description:** Normalizes informal slang terms to standard university terms.
* **Taxonomy:** Slang dictionaries are split into six distinct categories:
  * `Academic` (e.g., *back* $\rightarrow$ *backlog*, *internals* $\rightarrow$ *internal assessment*).
  * `Administrative` (e.g., *proxy* $\rightarrow$ *attendance impersonation*, *OD* $\rightarrow$ *on-duty leave*).
  * `Financial` (e.g., *challan* $\rightarrow$ *payment receipt*, *fees counter* $\rightarrow$ *Accounts Department*).
  * `Hostel` (e.g., *mess dues* $\rightarrow$ *hostel dining clearance*).
  * `Transport` (e.g., *pass* $\rightarrow$ *bus permit*).
  * `Examination` (e.g., *recheck* $\rightarrow$ *re-evaluation*, *reval* $\rightarrow$ *revaluation*).
  * `Certificates` (e.g., *no dues* $\rightarrow$ *clearance certificate*).
* **Confidence Thresholds:**
  * **Confidence $>0.95$ [Automatic]:** Substitute slang with the canonical term.
  * **Confidence $0.80\text{–}0.95$ [Warn]:** Substitute slang but log the trace mutation.
  * **Confidence $<0.80$ [Fallback]:** Retain original slang word, log the term to the continuous learning queue.

### 3.5 Acronym Expansion
* **Description:** Expands university abbreviations.
* **Confidence Thresholds:**
  * **Confidence $>0.95$ [Automatic]:** Automatically expand to the canonical form.
  * **Confidence $0.70\text{–}0.95$ [OR Expansion]:** Inject both candidate expansions (e.g., *COE* $\rightarrow$ "Controller of Examinations" OR "Center of Excellence") into the expanded query payload.
  * **Confidence $<0.70$ [Fallback]:** Do not expand. Retain original acronym.

### 3.6 University Vocabulary Mapping
* **Description:** Maps colloquial terms to official university document vocabulary.
* **Confidence Thresholds:**
  * **Confidence $>0.90$ [Automatic]:** Map source term to target term.
  * **Confidence $0.70\text{–}0.90$ [Warn]:** Map term and log diagnostic trace.
  * **Confidence $<0.70$ [Fallback]:** Retain the user's original term.

### 3.7 Query Normalization
* **Description:** Executes standard cleaning steps (lowercase, Unicode normalization, stripping punctuation). Stop-word removal preserves negations.
* **Rules:** Deterministic. No thresholds applied.

### 3.8 Intent & Entity Extraction
* **Description:** Detects user intent and extracts specific metadata entities.
* **Confidence Thresholds:**
  * **Confidence $>0.85$ [Automatic]:** Map intent and register entities as active metadata filters.
  * **Confidence $0.70\text{–}0.85$ [Warn]:** Register the entities but flag them as low-confidence.
  * **Confidence $<0.70$ [Fallback]:** Do not use entities for filtering. Pass them to the retrieval model as unindexed text tokens only.

### 3.9 Semantic Query Expansion
* **Description:** Appends synonyms to the query.
* **Rules:** Deterministic based on approved vocabulary maps. No stochastic expansion.

---

## 4. Multi-Tenant Isolation & Institution Configuration Packs

IQUE supports multi-tenant isolation with fallback matching and structured tenant initialization.

```
                 ┌────────────────────────────────┐
                 │       Tenant Dictionary        │ (Priority 1: Local)
                 └───────────────┬────────────────┘
                                 │ (Override matches)
                                 ▼
                 ┌────────────────────────────────┐
                 │       Global Dictionary        │ (Priority 2: System Default)
                 └───────────────┬────────────────┘
                                 │ (Read-only fallbacks)
                                 ▼
                 ┌────────────────────────────────┐
                 │    Merged Active Dictionary    │
                 └────────────────────────────────┘
```

### 4.1 Merging Logic
1. IQUE loads the requested tenant's dictionary (`Tenant Dictionary`) and the system-wide default dictionary (`Global Dictionary`).
2. Terms defined in the `Tenant Dictionary` override terms in the `Global Dictionary`.
3. If a term is not found in the `Tenant Dictionary`, the engine falls back to the `Global Dictionary` definition.
4. The merged dictionary is cached in Redis using a tenant-specific cache key structure.

### 4.2 Institution Configuration Packs
To simplify tenant onboarding, universities configure their vocabularies using a single, versioned **Institution Configuration Pack** (packaged as a structured JSON/YAML payload). When onboarding a new institution, the administrator uploads their document corpus and uploads their Configuration Pack, immediately priming the pre-retrieval engine.

#### Pack Schema Example (ITM University):
```yaml
tenant_id: "itm-university-id-9988"
pack_version: "1.0.0"
institution_name: "ITM University"
acronyms:
  - acronym: "TC"
    expansion: "Transfer Certificate"
  - acronym: "ERP"
    expansion: "Integrated Student Enterprise Portal"
departments:
  - source: "accounts"
    canonical: "Finance & Accounts Office"
  - source: "admin block"
    canonical: "Administrative Directorate"
buildings:
  - source: "block a"
    canonical: "Ramanujan Science Block"
certificates:
  - source: "no dues"
    canonical: "Clearance and Dues Settlement Certificate"
exam_terms:
  - source: "reval"
    canonical: "Answer Sheet Revaluation"
slang:
  - term: "back lag gayi"
    canonical: "academic backlog status"
    category: "academic"
```

---

## 5. Dictionary Versioning & Rollbacks

All dictionary alterations are version-controlled. Mappings are never overwritten directly.

### 5.1 Versioning Lifecycle
* **Active Version:** The current dictionary version used for active user queries.
* **Draft Version:** Staged changes undergoing review.
* **Rollback:** Administrators can restore previous versions.

```
       Create draft ──▶ Admin edits ──▶ Publish (V1.0 → V1.1)
            ▲                                 │
            │                                 ▼
            └─────────── Rollback ────────────┘
```

When a dictionary version is published, the cache is invalidated, and the new version is loaded into memory.

---

## 6. Cache Design

To support low latency, IQUE utilizes a three-tier hierarchical caching architecture.

```
                 ┌────────────────────────────────┐
                 │            L1 Cache            │ (Local Memory, <1ms)
                 └───────────────┬────────────────┘
                                 │ (Miss)
                                 ▼
                 ┌────────────────────────────────┐
                 │            L2 Cache            │ (Redis, <2ms)
                 └───────────────┬────────────────┘
                                 │ (Miss)
                                 ▼
                 ┌────────────────────────────────┐
                 │            L3 Cache            │ (PostgreSQL, 5-10ms)
                 └────────────────────────────────┘
```

### 6.1 Cache Details
* **L1 Cache (Local Memory):** High-frequency lookups (acronyms, common spelling corrections, stop-word arrays) are cached in FastAPI worker RAM using local memory cache helpers. (TTL: 10 minutes).
* **L2 Cache (Redis):** Fully merged tenant-specific slang, acronym, and vocabulary dictionaries are cached in Redis under the key `ique:tenant:{tenant_id}:{dictionary_type}:v{version_number}`. (TTL: 24 hours, invalidated on new publication).
* **L3 Cache (Database):** The persistent PostgreSQL tables serving as the source of truth.

---

## 7. Retrieval Safety Validator & Query Intent Preservation Score (QIPS)

The **Retrieval Safety Validator** uses a formal metric—the **Query Intent Preservation Score (QIPS)**—to guarantee that query mutations do not result in semantic drift.

```
[Original Query] ──▶ [IQUE Pipeline] ──▶ [Processed Query]
       │                                        │
       └───────────▶ [Semantic Similarity] ◀────┘
                             │
                             ▼
                 [Compute QIPS (0.0 - 1.0)]
                             │
                  QIPS >= Safety Threshold?
                  ├── Yes ──▶ Log QIPS Telemetry ──▶ Run Processed Query
                  └── No  ──▶ Raise Safety Warning ──▶ Fallback to Original
```

### 7.1 QIPS Calculation Mechanics
The QIPS measures the semantic similarity between the raw user query and the final processed query. It is calculated using a lightweight character n-gram overlap model combined with a fast sentence-transformer embedding (BGE-M3) cosine similarity calculation:

$$
\text{QIPS} = w \cdot \text{CosineSim}(E(\text{orig}), E(\text{proc})) + (1 - w) \cdot \text{JaccardDistance}(\text{orig}, \text{proc})
$$

Where:
* $E(x)$ represents the embedding vector.
* $w$ is a configuration weight parameter (default: `0.70`).
* Jaccard Distance acts as a lexical fallback.

### 7.2 Validation Rules
* **QIPS Telemetry Logging:** Every transaction logs the resulting QIPS score directly to the query trace telemetry database (`ique_query_logs.qips`).
* **Threshold Check:** If QIPS is $\ge 0.80$ (configurable via `IQUE_SAFETY_THRESHOLD`), the processed query proceeds to hybrid retrieval.
* **Fallback Trigger:** If QIPS falls below the safety threshold, the system discards the processed query, issues an observability warning flag (`IQUE_SAFETY_FALLBACK`), logs the trace to database analytics, and fallback-routes the **original raw user query** to the search engine.
* **Drift Tracking:** Telemetry aggregates rolling average QIPS statistics (daily/weekly) to flag semantic decay caused by malicious queries or dictionary over-tuning.

---

## 8. Database Schema

```sql
-- Dictionary Versions
CREATE TABLE ique_dictionary_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    dictionary_type VARCHAR(50) NOT NULL CHECK (dictionary_type IN ('slang', 'acronym', 'vocabulary')),
    version_number INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(255) NOT NULL,
    CONSTRAINT unique_version_per_tenant_type UNIQUE (tenant_id, dictionary_type, version_number)
);

-- Slang Dictionary (Versioned & Categorized)
CREATE TABLE ique_slang_dictionary (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    version_id UUID REFERENCES ique_dictionary_versions(id) ON DELETE CASCADE,
    slang_term VARCHAR(255) NOT NULL,
    canonical_term VARCHAR(255) NOT NULL,
    category VARCHAR(50) NOT NULL CHECK (category IN ('academic', 'administrative', 'financial', 'hostel', 'transport', 'examination', 'certificates')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_ique_slang_lookup ON ique_slang_dictionary(tenant_id, version_id, slang_term);

-- Acronym Dictionary (Versioned)
CREATE TABLE ique_acronym_dictionary (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    version_id UUID REFERENCES ique_dictionary_versions(id) ON DELETE CASCADE,
    acronym VARCHAR(100) NOT NULL,
    expanded_form VARCHAR(255) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_ique_acronym_lookup ON ique_acronym_dictionary(tenant_id, version_id, acronym);

-- Vocabulary Mapping (Versioned)
CREATE TABLE ique_vocabulary_mapping (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    version_id UUID REFERENCES ique_dictionary_versions(id) ON DELETE CASCADE,
    source_term VARCHAR(255) NOT NULL,
    target_term VARCHAR(255) NOT NULL,
    category VARCHAR(100) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_ique_vocab_lookup ON ique_vocabulary_mapping(tenant_id, version_id, source_term);

-- Log table updated to store QIPS
ALTER TABLE ique_query_logs ADD COLUMN qips DOUBLE PRECISION DEFAULT 1.0;
```

---

## 9. Failure Modes & Degradation Behavior

IQUE defines fallback behaviors for potential pipeline failures to prevent service outages.

| Failure Event | Impact | Mitigation / Degradation Behavior |
|---|---|---|
| **Language Detector Crash** | High | Default to `English` language profile and continue processing. Log a critical alert. |
| **Dictionary DB Unavailable** | Critical | Fallback to active Redis cache (L2). If L2 is also unavailable, bypass IQUE expansions and route raw query. |
| **Redis Cache Offline** | Medium | Bypass L2. Route lookups directly to L3 (PostgreSQL). Expect temporary latency increase ($+5\text{ms}$). |
| **BK-Tree Init Failure** | High | Disable BK-Tree typo correction. Fallback to standard word-level edit distance matching. |
| **Typo Engine Crash** | High | Disable typo correction stage completely. Continue executing subsequent stages (slang, acronyms). |

---

## 10. Performance Budget

To meet the 3.0s total query pipeline latency budget, the pre-retrieval IQUE pipeline is capped at **30ms**.

| Pipeline Stage | Maximum Latency Budget | Dependency |
|---|---|---|
| Language Detection | $<2\text{ ms}$ | fastText in-memory classifier |
| Query Classification | $<4\text{ ms}$ | Local linear classifier |
| Typo Correction | $<5\text{ ms}$ | SymSpell + RAM dictionary |
| Slang Resolution | $<2\text{ ms}$ | L1 Memory lookup |
| Acronym Expansion | $<1\text{ ms}$ | L1 Memory lookup |
| Vocabulary Mapping | $<2\text{ ms}$ | L1/L2 cache lookup |
| Query Normalization | $<1\text{ ms}$ | RAM string modifications |
| Intent Detection | $<5\text{ ms}$ | Local model classification |
| Entity Extraction | $<5\text{ ms}$ | Local model classification |
| Safety Validator (QIPS) | $<3\text{ ms}$ | Local similarity check |
| **Total IQUE Overhead** | **$<30\text{ ms}$** | |

---

## 11. Evaluation & Quality Gates Framework

To satisfy the mandate of **never reducing retrieval quality**, every code release or dictionary modification is evaluated using a structured validation harness.

### 11.1 Query Understanding Benchmark (IQUE Benchmark)
We maintain a test suite targeting the parsed correctness of IQUE itself. This benchmark is composed of query splits categorized by difficulty features. Performance target rates are published in the CI log after each evaluation run:

| Benchmark Category | Target Accuracy | Metric Measured | Description |
|---|---|---|---|
| **English** | $99.0\%$ | Exact Intent Match | Matches standard formal English academic inputs. |
| **Hindi** | $95.0\%$ | Intent + Entity Match | Analyzes queries submitted in Devanagari script. |
| **Hinglish** | $97.0\%$ | Intent + Translation Match | Evaluates transliterated Romanized Hindi syntax. |
| **Typos** | $98.0\%$ | Typo Success % | Confirms correction accuracy against valid campus vocabulary. |
| **Acronyms** | $99.0\%$ | Expansion Precision | Verifies expansion matches campus standards. |
| **Slang** | $96.0\%$ | Slang Recognition % | Measures matching over partitioned slang dictionaries. |
| **Mixed Language** | $94.0\%$ | Classification F1 | Verifies code-switched boundaries identification. |
| **Multi-Intent** | $92.0\%$ | Multi-Label accuracy | Assesses queries seeking duplicate distinct records. |
| **OOV Words** | $<2.0\%$ error | Over-correction rate | Evaluates if valid custom terms are mutated. |

### 11.2 A/B Evaluation Mode
Before promoting any new dictionary configuration package (e.g. upgrading custom mappings from version `1.1` to `1.2`), administrators run a comparative shadow execution check:

```
                  ┌───────────────────────────────┐
                  │   1,000 baseline queries      │
                  └───────────────┬───────────────┘
                                  │
                  ┌───────────────┴───────────────┐
                  │                               │
                  ▼                               ▼
     ┌────────────────────────┐      ┌────────────────────────┐
     │    Old Dictionary      │      │    New Dictionary      │
     │     (Active v1.1)      │      │      (Draft v1.2)      │
     └────────────┬───────────┘      └────────────┬───────────┘
                  │                               │
                  ▼                               ▼
     ┌────────────────────────┐      ┌────────────────────────┐
     │    Hybrid Search       │      │    Hybrid Search       │
     └────────────┬───────────┘      └────────────┬───────────┘
                  │                               │
                  ▼ (Compute Retrieval metrics)   ▼
             Recall@5, NDCG@5                Recall@5, NDCG@5
                  │                               │
                  └───────────────┬───────────────┘
                                  │ (Compare Performance)
                                  ▼
                     New Metrics >= Old Metrics?
                     ├── Yes ──▶ Promote to Active
                     └── No  ──▶ Reject / Abort
```

1. The test runner pulls a representative corpus of 1,000 past queries.
2. It processes the queries through both the `Active` and the proposed `Draft` dictionaries.
3. It measures Recall@5, MRR, and NDCG@5 metrics against the database test corpus.
4. **Promotion Rule:** The draft is promoted to `active` status only if the new metrics show no regression compared to the baseline score (Delta $\ge 0.00$).

### 11.3 Retrieval Compatibility Tests
IQUE releases undergo automated validation testing inside the pipeline. The integration test suite asserts:
* **No Recall Decrease:** Recall@5 and Recall@10 must meet or exceed previous releases.
* **No RRF Ordering Regression:** The Rank Order of returned documents in RRF fusion must maintain a Kendall’s Tau correlation of $\ge 0.95$ when executing matching control queries.
* **No Reranker Degradation:** Reranker scoring variance must remain under $\pm 1\%$ across test runs.
* **Performance Budget Compliance:** Total IQUE execution time must stay under the maximum allocation ($30\text{ms}$).
* **Grounded Citation Coverage:** Grounded generation validation ensures that the percentage of returned answers mapped to active circulars does not decrease.

---

## 12. Observability & Retrieval Impact Dashboard

IQUE exposes real-time performance indicators to audit pre-retrieval effectiveness.

### 12.1 Metrics Captured
* `ique_qips_rolling_average` (gauge): Tracks query semantic preservation.
* `ique_safety_fallbacks_total` (counter): Count of safety validations that triggered raw fallbacks.
* `ique_oov_rate` (counter): Logs terms falling completely outside institutional vocabularies.

### 12.2 Retrieval Impact Dashboard
A dashboard exposes the overall impact of IQUE on system quality.

```
 ┌────────────────────────────────────────────────────────┐
 │               RETRIEVAL IMPACT DASHBOARD               │
 ├────────────────────────────────────────────────────────┤
 │                                                        │
 │   IQUE Pipeline ──────▶ Recall Improvement (+18.4%)    │
 │                        ├── MRR Improvement    (+12.1%) │
 │                        ├── NDCG Improvement   (+14.2%) │
 │                        ├── Latency Overhead   (+12ms)  │
 │                        ├── Precision Change   (+3.2%)  │
 │                        └── Rolling QIPS Avg   (0.96)   │
 │                                                        │
 └────────────────────────────────────────────────────────┘
```

---

## 13. Implementation Roadmap

```
Phase 1: Database, Versioning & Packs (Weeks 1-2)
  ├── Implement versioned schema tables in PostgreSQL
  ├── Design YAML/JSON Institution Configuration Pack parser
  └── Build dictionary merge and cache mechanisms

Phase 2: Core Normalization (Weeks 3-4)
  ├── Implement multi-taxonomy slang engine & acronym expander
  └── Develop local language detection and query classification models

Phase 3: Typo & Validation Engines (Weeks 5-6)
  ├── Develop SymSpell + BK-Tree typo corrector with double-metaphone matching
  └── Build the Semantic Safety Validator loop and QIPS telemetry

Phase 4: Integration & Quality Gates (Weeks 7-8)
  ├── Expose FastAPI CRUD version endpoints and A/B shadow tester
  └── Deploy IQUE pre-retrieval pipeline inside app/retrieval/ services
```

---

# Changelog

* **v1.2** — Added the Query Intent Preservation Score (QIPS) details, Institution Configuration Packs parsing structures, detailed IQUE Query Understanding Benchmarking targets, A/B Shadow Evaluation deployment mode, and automated Retrieval Compatibility quality gates.
* **v1.1** — Added the Retrieval Integrity Contract, specific Hinglish classification structures, confidence thresholds for all modules, L1/L2/L3 caching strategy, versioning/rollback rules, query classification steps, expanded typo engine (BK-Tree + Phonetic), multi-taxonomy slang schema, safety validator fallback loop, and failure mode analysis.
* **v1.0** — Initial Technical Design Document for the Intelligent Query Understanding Engine (IQUE) created for CampusAtlas architecture review.

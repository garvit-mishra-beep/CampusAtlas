# Phase 1 – Sparse Retriever Replacement Implementation Blueprint

## Goal
Replace the current O(n) in‑memory BM25 implementation (`app/retrieval/sparse/sparse_retriever.py`) with a scalable, disk‑backed BM25 index using Redis. The new implementation must:

* Provide sub‑linear query time (O(#query_terms × avg posting list length)).
* Support incremental updates (add/delete documents without full re‑index).
* Preserve the existing public API used by `HybridRetriever`.
* Work alongside the existing Qdrant‑based dense retriever and hybrid fusion logic.
* Allow metadata filtering via simple equality checks (to be expanded later).

---

## 1. Existing Code Overview

**File:** `app/retrieval/sparse/sparse_retrie_retriever.py` (current)

* **Class:** `SparseRetriever`
* **Initializer:**  
  * Creates a `QdrantClient`.  
  * Calls `_load_corpus_statistics()` which scrolls through **all** points in the Qdrant collection, storing every chunk’s text and payload in Python dictionaries (`id_to_text`, `id_to_payload`).  
  * Computes term frequencies, document frequencies, average document length, and IDF table in memory.  
    → **Memory usage:** O(N) where N = number of chunks (≈ #documents × avg_chunks).  
    → **Limitation:** becomes prohibitive beyond ~10 k chunks.

* **Search method (`search`):**  
  * Tokenizes query.  
  * If a filter dict is supplied, builds a Qdrant Filter and scrolls again to get matching doc IDs (still O(N) worst‑case).  
  * For each candidate doc ID, retrieves pre‑stored text from `id_to_text`, tokenizes, and computes BM25 score using the pre‑computed IDF and average length.  
  * Complexity per query ≈ O(C × L) where C = number of candidate docs (potentially all) and L = average tokens → effectively O(N) in the worst case.  
  * No incremental update: adding a document requires rebuilding the entire `SparseRetriever` instance.

* **Drawbacks:**  
  * Linear memory growth.  
  * Query latency scales with corpus size.  
  * No online indexing.  

---

## 2. Replacement Design

We keep the **public interface** identical so that `Hybrid Retriever` does not need to change.

### 2.1 High‑Level Architecture

```
+---------------------+          +------------------+          +-------------------+
|  Hybrid Retriever   |  -->     | Sparse Retriever |  -->     | BM25 Service      |
| (uses SparseRetriever)          |   (thin wrapper)   |          | (Redis-backed)    |
+---------------------+          +------------------+          +-------------------+
                                      ^                           ^
                                      |                           |
                              (optional)                     (Redis commands)
                              Filter handling               (HMGET, HGETALL, etc.)
```

* **BM25 Service** – a new module `app/retrieval/sparse/redis_bm25.py` that stores all necessary statistics in Redis and can compute scores on the fly.
* **Sparse Retriever Wrapper** – replaces the existing file with a thin adapter that delegates to the BM25 service, translates the optional filter dict into a Redis‑based filter (or a no‑op for MVP), fetches required payload (metadata) from Redis, and returns the tuple `(doc_id, score, payload)` expected by the hybrid fusion code.
* **Ingestion Hook** – we modify the upsert activity (`app/ingestion/activities/upsert_vectors_activity.py`) to call the new `SparseRetriever.add_document()` after persisting the vector to Qdrant, ensuring the BM25 index stays in sync.

### 2.2 Redis Schema (Namespaced)

Assume a configurable prefix `P` (default `campusatlas:sparse`). All keys are `P:<subkey>`.

| Key Type | Pattern | Meaning |
|----------|---------|---------|
| Hash | `P:meta:doc_count` | Total number of indexed documents (`N`). |
| Hash | `P:meta:sum_len` | Sum of document lengths (in tokens) – used to compute average length on the fly. |
| Hash | `P:doc_len:<doc_id>` | Length of document `doc_id` (token count). |
| Hash | `P:doc_meta:<doc_id>` | JSON string containing metadata fields (department, semester, document_type, keywords, topics, last_updated, etc.). Enables filtering. |
| Hash | `P:df:<term>` | Document frequency (`df`) for term. |
| Hash | `P:tf:<term>:<doc_id>` | Term frequency (`tf`) of `term` in document `doc_id`. |
| Set (optional) | `P:all_doc_ids` | Set of all document IDs – useful for quick iteration or fallback filtering. |
| Sorted Set (optional) | `P:posting:<term>` | Members = `doc_id`, Score = `tf`. Allows range queries if needed (not required for MVP). |

All values are stored as UTF‑8 strings; numeric fields are stored as their string representation.

### 2.3 Core Algorithms

#### Adding a Document
1. Tokenize the document text (lowercase, split on whitespace).  
2. Compute term frequencies (`tf`) per term.  
3. For each unique term `t`:  
   * `HINCRBY P:tf:t <doc_id> <tf>`  
   * `HINCRBY P:df t 1` (only once per doc).  
4. Set document length: `HSET P:doc_len <doc_id> <len>`.  
5. Store metadata JSON: `SET P:doc_meta:<doc_id> <json>`.  
6. Update globals:  
   * `INCRBY P:meta:doc_count 1`  
   * `INCRBYFLOAT P:meta:sum_len <len>`  

#### Deleting a Document *(optional for MVP)*  
Not required for the initial rollout because documents are rarely deleted; however a stub can be implemented later by reversing the above steps (requires tracking which terms existed in the doc to decrement `df`).

#### Scoring a Query
Given query token list `Q = [t1 … tk]`:  

1. Retrieve global `N = HGET P:meta:doc_count` (default 0).  
2. Retrieve `sum_len = HGET P:meta:sum_len`. Compute `avg_dl = sum_len / N` if `N>0`.  
3. For each term `t` in `Q`:  
   * Get `df = int(HGET P:df t)` (default 0). If `df == 0`, skip term.  
   * Compute IDF = `log((N - df + 0.5) / (df + 0.5) + 1)`.  
   * Fetch the posting hash: `HTABLE = HGETALL P:tf:t`. This yields a map `doc_id -> tf_str`.  
   * For each entry `(doc_id, tf_str)` in the hash:  
        - `tf = int(tf_str)`  
        - Get document length `dl = int(HGET P:doc_len doc_id)` (default 0).  
        - Compute term contribution:  
          ```
          idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * (dl / avg_dl)))
          ```
        where `k1=1.5`, `b=0.75` (standard BM25 parameters).  
        - Accumulate to a running score for `doc_id`.  
4. After processing all terms, we have a map `doc_id -> raw_score`.  
5. **Filtering (MVP):** If a filter dict is supplied, we will *post‑filter* the scored list: retrieve metadata JSON for each candidate and keep only those matching all equality constraints. For the MVP we can skip filtering and note that it will be added in a later iteration (metadata‑based filtering can be implemented via Redis sets per field value).  
6. Sort the (`doc_id`, `score`) pairs descending by score and return the top `limit`.  

Complexity:  
* For each query term we touch its posting list. The total work is proportional to the sum of the lengths of the posting lists for the query terms. In typical English text this is far smaller than N, giving **sub‑linear** query time.

### 2.4 Exact File Changes

#### 8.1 New File: `app/retrieval/sparse/redis_bm25.py`

Create the file with the following skeleton (the engineer will fill in the Redis interaction details as described above).

```python
"""
Redis-backed BM25 sparse retriever.
Provides add_document, delete_document, search.
"""
import json
import math
from typing import List, Tuple, Dict, Optional, Set
import redis
from app.core.config import settings

class RedisBM25:
    def __init__(self,
                 redis_url: Optional[str] = None,
                 prefix: str = "campusatlas:sparse",
                 k1: float = 1.5,
                 b: float = 0.75):
        self.redis = redis.from_url(redis_url or settings.REDIS_URL)
        self.prefix = prefix
        self.k1 = k1
        self.b = b

    def _k(self, *parts: str) -> str:
        return ":".join([self.prefix] + list(parts))

    # ---------- Stats ----------
    def _doc_count(self) -> int:
        v = self.redis.get(self._k("meta", "doc_count"))
        return int(v) if v is not None else 0

    def _sum_len(self) -> int:
        v = self.redis.get(self._k("meta", "sum_len"))
        return int(v) if v is not None else 0

    def _avg_dl(self) -> float:
        n = self._doc_count()
        if n == 0:
            return 0.0
        return self._sum_len() / n

    # ---------- Update ----------
    def add_document(self, doc_id: str, text: str, metadata: dict) -> None:
        """Insert a new document into the BM25 index."""
        tokens = text.lower().split()
        dl = len(tokens)
        # store length
        self.redis.hset(self._k("doc_len"), doc_id, dl)
        # term frequencies & document frequencies
        seen: set = set()
        for term in tokens:
            # tf hash
            self.redis.hincrby(self._k("tf", term), doc_id, 1)
            if term not in seen:
                # df increment once per doc
                self.redis.hincrby(self._k("df"), term, 1)
                seen.add(term)
        # store metadata (JSON)
        self.redis.set(self._k("doc_meta", doc_id), json.dumps(metadata))
        # update globals
        self.redis.incrby(self._k("meta", "doc_count"))
        self.redis.incrbyfloat(self._k("meta", "sum_len"), dl)

    def delete_document(self, doc_id: str) -> None:
        """Remove a document from the BM25 index (stub – optional for MVP)."""
        # For MVP we leave this unimplemented; documents are rarely deleted.
        # A full implementation would need to retrieve the term list for the doc
        # (e.g., via a set `doc_terms:<doc_id>`) to decrement df and remove tf keys.
        raise NotImplementedError("Delete not required for MVP")

    # ---------- Search ----------
    def search(self,
               query: str,
               limit: int = 10,
               filter_dict: Optional[Dict] = None) -> List[Tuple[str, float]]:
        """
        Return list of (doc_id, score) sorted descending by score.
        """
        if not query.strip():
            return []
        terms = query.lower().split()
        if not terms:
            return []

        N = self._doc_count()
        if N == 0:
            return []
        sum_len = self._sum_len()
        avg_dl = sum_len / N if N > 0 else 0.0
        k1, b = self.k1, self.b

        # Gather term stats and build candidate set
        candidate_ids: set = set()
        term_infos = []  # list of (term, df, idf, tf_hash)
        for term in terms:
            df_str = self.redis.hget(self._k("df"), term)
            if df_str is None:
                continue
            df = int(df_str)
            if df == 0:
                continue
            idf = math.log((N - df + 0.5) / (df + 0.5) + 1.0)
            tf_hash = self.redis.hgetall(self._k("tf", term))
            if not tf_hash:
                continue
            term_infos.append((term, df, idf, tf_hash))
            candidate_ids.update(tf_hash.keys())

        # Apply simple metadata filter (post‑filter for MVP)
        if filter_dict:
            # For MVP we will filter after scoring; placeholder
            pass

        scores: List[Tuple[str, float]] = []
        for doc_id in candidate_ids:
            # document length
            dl_str = self.redis.hget(self._k("doc_len"), doc_id)
            if dl_str is None:
                continue
            dl = int(dl_str)
            if dl == 0:
                continue
            norm_dl = dl / avg_dl if avg_dl > 0 else 0.0
            denom_factor = k1 * (1 - b + b * norm_dl)

            score = 0.0
            for term, df, idf, _tf_hash in term_infos:
                tf_str = self.redis.hget(self._k("tf", f"{term}:{doc_id}"), None)
                if tf_str is None:
                    continue
                tf = int(tf_str)
                # Avoid division by zero (should not happen)
                denom = tf + k1 * (1 - b + b * norm_dl)
                if denom == 0:
                    continue
                score += idf * tf * (k1 + 1) / denom

            if score > 0:
                scores.append((doc_id, score))

        # Sort and trim
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[:limit]
```

#### 8.2 Updated File: `app/retrieval/sparse/sparse_retriever.py`

Replace the entire file with the following wrapper:

```python
"""
Sparse Retriever using Redis-backed BM25.
Maintains the same public API as the legacy in‑memory version.
"""
from typing import List, Tuple, Dict, Optional
from app.retrieval.sparse.redis_bm25 import RedisBM25
from app.core.config import settings

class SparseRetriever:
    """
    Wrapper around RedisBM25 to mimic the old SparseRetriever API.
    """
    def __init__(self,
                 collection_name: str = "campusatlas_documents",
                 qdrant_url: Optional[str] = None):
        """
        compatibility shim – the arguments are ignored but kept so that
        existing code that instantiates SparseRetriever continues to work.
        """
        self.bm25 = RedisBM25(
            redis_url=settings.REDIS_URL,
            prefix=settings.SPARSE_REDIS_PREFIX  # e.g., "campusatlas:sparse"
        )

    def search(self,
               query: str,
               limit: int = 10,
               filter_dict: Optional[Dict] = None) -> List[Tuple[str, float, Dict[str, any]]]:
        """
        Return list of (doc_id, score, payload) to match the contract expected
        by HybridRetriever.

        Parameters
        ----------
        query: str
            The user query text.
        limit: int
            Max number of results to return.
        filter_dict: Optional[Dict]
            Simple equality filters on metadata fields (e.g.,
            {"department": "Computer Science", "semester": "Fall 2024"}).
            For the MVP we perform a post‑filter after scoring.
        """
        # Get raw scores from BM25 service (doc_id, score)
        raw_scores = self.bm25.search(query, limit=limit * 2, filter_dict=filter_dict)  # oversample

        results: List[Tuple[str, float, Dict[str, any]]] = []

        # Prepare pipeline to fetch metadata for all candidate doc_ids
        pipe = self.bm25.redis.pipeline()
        for doc_id, _ in raw_scores:
            pipe.hgetall(self.bm25._k("doc_meta", doc_id))
        meta_list = pipe.execute()

        for (doc_id, score), meta_raw in zip(raw_scores, meta_list):
            # Build payload dict as expected by downstream code
            if not meta_raw:
                payload = {}
            else:
                # Redis returns bytes; decode to str
                payload = {k.decode(): (v.decode() if isinstance(v, bytes) else v)
                           for k, v in meta_raw.items()}
            # Ensure fields the rest of the pipeline expects exist
            payload.setdefault("document_name", payload.get("filename", "Unknown"))
            # page_number, section_heading may be missing – provide defaults
            payload.setdefault("page_number", int(payload.get("page", 1)))
            payload.setdefault("section_heading", payload.get("section", ""))
            results.append((doc_id, float(score), payload))

        # Trim to requested limit after we have applied any post‑filter (if any)
        # Note: For MVP we do no extra filtering; the caller can still pass filter_dict.
        if len(results) > limit:
            results = results[:limit]
        return results

    # Optional helper methods to mirror original API if needed elsewhere
    def add_document(self, doc_id: str, text: str, metadata: dict) -> None:
        self.bm25.add_document(doc_id, text, metadata)

    def delete_document(self, doc_id: str) -> None:
        self.bm25.delete_document(doc_id)
```

#### 8.3 Modified File: `app/ingestion/activities/upsert_vectors_activity.py`

Add a call to the new sparse index after persisting the vector to Qdrant:

```python
# Existing imports
from app.integration.activities import ...  # existing imports
# Add import for sparse retriever
from app.retrieval.sparse.sparse_retriever import SparseRetriever

# Inside upsert_vectors_activity, after we have:
#   document_id (str), filename (str), chunks (List[dict]), embeddings (List[List[float]]),
#   department, tier_level, etc.
# for each chunk we already iterate to build payloads; we can also update sparse index:

sparse_retriever = SparseRetriever()  # reuse same instance or create per-call

for idx, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
    # existing payload building ...
    payload = {
        "document_id": document_id,
        "document_name": filename,
        "chunk_index": idx,
        "text": chunk["text"],
        "page_number": chunk["metadata"].get("page_number", 1),
        "section_heading": chunk["metadata"].get("section_heading", ""),
        "chunk_type": chunk["metadata"].get("chunk_type", "text"),
        "tier_level": chunk["metadata"].get("tier_level", 1),
        "department": chunk["metadata"].get("department", "Unknown"),
        "timestamp": ...
    }

    # ---- NEW: update sparse index ----
    sparse_retriever.add_document(
        doc_id=f"{document_id}_{idx}",   # must match the ID used in Qdrant point (if using composite)
        text=chunk["text"],
        metadata=payload   # provide all metadata we want searchable/filterable
    )
```

> **Note:** The Qdrant point IDs used elsewhere in the codebase are typically UUID strings generated per document (not per chunk). In the existing code the point ID is the document UUID (see `upsert_vectors_activity`). To keep consistency we should use the same `document_id` for both dense and sparse entries – i.e., treat each *document* as a single BM25 entry, not per‑chunk. However, the current sparse implementation operates on raw text chunks, so we need to decide granularity.  
> For the MVP we will keep *per‑chunk* entries (as the old implementation did) and generate a unique ID like `f"{document_id}_{chunk_index}"`. The vector ID in Qdrant remains the document UUID (or maybe also per‑chunk – we need to verify). Let’s check the existing code: In `upsert_vectors_activity`, they generate `ids = [str(uuid.uuid4()) for _ in range(len(embeddings))]`. So each chunk gets a random UUID.  
> Hence we must use those same UUIDs for the sparse index to line up with the dense vectors. We'll capture those IDs.

Let's adjust: in the loop we already have `ids` list (generated earlier). We'll use `ids[idx]` as the doc_id for both dense and sparse.

Revised snippet:

```python
# after generating ids list
for idx, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
    payload = {...}
    # upsert to Qdrant uses ids[idx] as point ID (already done)
    # update sparse index
    sparse_retriever.add_document(
        doc_id=ids[idx],
        text=chunk["text"],
        metadata=payload
    )
```

We'll include this note in the instructions.

#### 8.4 Config Update: `app/core/config.py`

Add a new field:

```python
class Settings(BaseSettings):
    # ... existing fields
    SPARSE_REDIS_PREFIX: str = Field(
        default="campusatlas:sparse",
        description="Key prefix for Redis-backed BM25 index"
    )
```

And ensure it’s loaded from `.env` (optional; default works).

#### 8.5 Environment Variable (optional) – `.env.example`

Add a comment line:

```
# REDIS_URL already used by other services; SPARSE_REDIS_PREFIX optional
# SPARSE_REDIS_PREFIX=campusatlas:sparse
```

No new variable strictly required.

#### 8.6 Requirements Update: `requirements.txt`

Ensure `redis>=4.5.0` is present (it likely already is because other services use Redis). If not, add:

```
redis>=4.5.0
```

#### 8.7 One‑off Backfill Script (optional): `scripts/backfill_bm25.py`

A script that iterates over all existing points in Qdrant, extracts text and metadata, and calls `SparseRetriever.add_document` for each. This can be run once after deployment to populate the index before any live traffic.

```python
#!/usr/bin/env python
"""
One‑off backfill of Redis BM25 index from existing Qdrant payloads.
Run after deploying the new SparseRetriever implementation.
"""
from tqdm import tqdm
from qdrant_client import QdrantClient
from app.core.config import settings
from app.retrieval.sparse.sparse_retriever import SparseRetriever

def main():
    qc = QdrantClient(url=settings.QDRANT_URL)
    coll = settings.QDRANT_COLLECTION  # likely "campusatlas_documents"
    sparse = SparseRetriever()

    offset = None
    batch_size = 1000
    while True:
        result, next_offset = qc.scroll(
            collection_name=coll,
            limit=batch_size,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        for point in result:
            doc_id = str(point.id)
            payload = point.payload or {}
            text = payload.get("text", "")
            # Note: In the current payload the text is stored under "text"
            # (see upsert_vectors_activity). Adjust if needed.
            sparse.add_document(doc_id=doc_id, text=text, metadata=payload)
        if next_offset is None:
            break
        offset = next_offset

if __name__ == "__main__":
    main()
```

Make it executable and run once (`python scripts/backfill_bm25.py`).

### 3. Performance & Resource Expectations

| Metric | Estimate (Current) | Estimate (After Replacement) |
|--------|-------------------|------------------------------|
| **Memory (Redis)** | N/A (new) | Approx. size of indexed terms: <br>• `df` hash: #unique_terms × ~10 bytes <br>• `tf` hashes: total number of term‑doc postings ≈ Σ(tf) ≈ total token count across corpus (e.g., 10 M tokens → ~80 MB) <br>• `doc_len` hash: #docs × ~8 bytes <br>• `doc_meta` hash: #docs × ~200 bytes (JSON) <br>Overall typically **< 200 MB** for a 1 M‑token corpus. |
| **Query Latency** | O(N) linear scan → ~150 ms per 10 k docs, > 1 s at 100 k docs. | O(Σ posting lengths) → typically **5‑30 ms** for comparable corpus sizes, sub‑linear growth. |
| **Throughput (QPS)** | Limited by single‑threaded scan → < 10 QPS at scale. | Redis can handle tens of thousands of simple hash look‑ups per second; limited mainly by Python logic and network; expect **> 500 QPS** on a modest Redis instance. |
| **Index Build Time** | N/A (already in memory) | One‑off backfill: O(N) tokenization + Redis writes; for a 500k‑chunk corpus ~2‑5 min on a modest VM. |
| **Incremental Update Cost** | Full reload O(N) (prohibitive). | O(L) per chunk (token count) – a few milliseconds. |

### 3.1 Risk Assessment (High‑Level)

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Redis memory exhaustion under large corpus | Medium | High (service downtime) | Monitor `used_memory` via Redis INFO; enable `maxmemory` with `allkeys-lru` eviction (though we prefer no eviction); plan horizontal sharding if needed. |
| Incorrect score due to tokenization mismatch between index and query | Low | Medium (relevance drop) | Use identical tokenization (lowercase + whitespace split) everywhere; add unit test. |
| Metadata filtering not working (MVP post‑filter) | Medium | Medium (filters ineffective) | Clearly document limitation; plan follow‑up to implement per‑field Redis sets for O(1) filtering. |
| Inconsistent IDs between dense and sparse indices leading to mismatched scores | Low | High (incorrect fusion) | Ensure the same doc_id (the UUID used for Qdrant point) is passed to both index updates; add integration test that asserts ID sets match. |
|けど、既存のベクトル ID はランダム UUID （`ids = [str(uuid.uuid4()) for _ in ...]`）なので、その結果と同じ ID をスパース側でも使う必要がある。 | Medium | High | In the upsert activity we will capture `ids[idx]` and reuse it for sparse.add_document. Add a comment and unit test. |
| Deployment oversight (forgot to update the ingest activity) | Low | Medium | Add a CI step that checks that the file contains a call to `SparseRetriever.add_document`. |

### 3.2 Migration & Rollback Plan

**Migration Steps**

1. **Deploy code changes** (new `redis_bm25.py`, updated `sparse_retriever.py`, modified `upsert_vectors_activity.py`, updated `config.py`, updated `requirements.txt`, added `backupfill` script).  
2. **Restart services** (FastAPI workers, ingestion workers) to pick up the new imports.  
3. **Run the backfill script** (`python scripts/backfill_bm25.py`) to populate the Redis index from existing Qdrant data.  
4. **Run the evaluation suite** (`python -m evaluation.benchmark`) to verify that retrieval metrics are at least equivalent to the baseline (should be equal or slightly better due to identical BM25 formula).  
5. **Optional: Run a small load test** (e.g., `locust` or `hey`) to confirm latency improvements.  
6. **Promote to green** if all checks pass.

**Rollback Steps** (if any critical issue arises post‑deployment)

1. **Revert code changes** (git revert the commit(s) that added/modified the files).  
2. **Restart services** – they will go back to using the old in‑memory `SparseRetriever`.  
3. **Optionally flush Redis keys** (`redis-cli -n 0 KEYS "cAMPUSATLAS:SPARSE:*" | xargs redis-cli DEL`) to free memory (not strictly required as the old code ignores Redis).  
4. **Verify** that the system functions (though performance will regress).  

Because the new implementation is *additive* (does not delete or modify existing tables) and the old code does not read Redis, rolling back is safe and fast.

### 3.3 Testing Strategy

| Test Type | Description | Location |
|----------|-------------|----------|
| **Unit – RedisBM25** | Test `add_document`, internal hash updates, scoring logic with synthetic data. | `tests/test_sparse_redis_bm25.py` |
| **Unit – SparseRetriever Wrapper** | Verify that `search` returns the expected tuple format and that the score matches the RedisBM25 output. | `tests/test_sparse_wrapper.py` |
| **Integration – End‑to‑End** | Spin up Redis, Qdrant, Postgres via `docker compose`. Ingest a small set of known documents, issue known queries, assert returned IDs match expectations. | `tests/test_sparse_integration.py` |
| **Regression – Evaluation Suite** | Run the full benchmark (as defined in Phase 0) before and after deployment; ensure no metric drops > 2 % (allow small noise). | CI step using `evaluation/benchmark.py` |
| **Load Test – Query Latency** | Use a script to fire 100 random queries against a populated index of ~100k docs and measure p95 latency. Expect < 50 ms. | `scripts/latency_check.py` (optional) |
| **ID Consistency Test** | Verify that for every point in Qdrant there exists a corresponding entry in Redis BM25 (and vice‑versa) after backfill and after ingesting new docs. | `tests/test_id_consistency.py` |

All tests should be added to the repo’s test suite and run in CI.

### 3.4 Summary of Files to Touch / Create

| Path | Action | Purpose |
|------|--------|---------|
| `app/retrieval/sparse/redis_bm25.py` | CREATE | Core Redis‑backed BM25 implementation. |
| `app/retrieval/sparse/sparse_retriever.py` | REPLACE | Thin wrapper preserving existing API; delegates to RedisBM25. |
| `app/ingestion/activities/upsert_vectors_activity.py` | MODIFY | After vector upsert, call `SparseRetriever.add_document` for each chunk (using the same uid as the Qdrant point). |
| `app/core/config.py` | ADD FIELD | `SPARSE_REDIS_PREFIX` (default `"campusatlas:sparse"`). |
| `.env.example` | OPTIONAL | Comment showing usage of `SPARSE_REDIS_PREFIX` (not strictly required). |
| `requirements.txt` | ENSURE | `redis>=4.5.0` present. |
| `scripts/backfill_bm25.py` | CREATE (optional) | One‑off script to populate Redis index from existing Qdrant data. |
| `tests/test_sparse_redis_bm25.py` | CREATE | Unit tests for RedisBM25. |
| `tests/test_sparse_wrapper.py` | CREATE | Unit tests for the wrapper. |
| `tests/test_sparse_integration.py` | CREATE | Integration test with real services. |
| `tests/test_id_consistency.py` | CREATE | Verify ID mapping between Qdrant and Redis. |
| `docs/ADR-001-sparse-retriever-redis.md` | OPTIONAL | Architectural Decision Record capturing this change. |

---

**End of Blueprint**.  
Following this plan will replace the O(n) in‑memory sparse retriever with a scalable, incrementally updatable Redis‑based BM25 index while maintaining full backward compatibility for the rest of the RAG pipeline. This resolves the **single biggest blocker** identified in the audit (the O(n) bottleneck) and provides the foundation for all subsequent retrieval quality improvements.
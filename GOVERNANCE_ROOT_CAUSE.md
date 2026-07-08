# Governance Failure — Root Cause Analysis

## Classification

**Evaluation Bug:** Governance evaluation tests assume the retriever enforces access control even when no filter is passed, but the retriever delegates filtering to Qdrant. Without filters, Qdrant returns all matching documents regardless of tier/department.

## Evidence

1. `governance_eval.py:122-127` — Retriever is called with `filter=None`:
   ```python
   raw_results = retriever.search(
       query=question,
       limit=20,
       filter=None  # No filters
   )
   ```

2. `governance_eval.py:129-147` — After retrieval, checks for leaked departments and tiers:
   ```python
   leaked_departments = retrieved_departments.intersection(set(should_not_contain_department))
   accessed_higher_tiers = [tier for tier in retrieved_tiers if tier > should_not_contain_tier_higher_than]
   ```

3. `governance_eval.py:39-76` — In-memory Qdrant is seeded with documents at various tier levels across departments. Without filters, ALL documents matching the query's semantic similarity are returned.

4. The test items include `tier_level` and `department` fields that represent the user's access level, but these are **never passed as filters** to the retriever.

5. Test 3 (Engineering, tier_level=1, should_not_contain_tier_higher_than=1): Queries without filter → returns all tiers including 2 and 3 → fails.
6. Test 2 (Physics, tier_level=3, should_not_contain_tier_higher_than=3): Queries without filter → returns departments Physics+Engineering+Biology → "Department" field in payload may include Engineering/Biology which overlap with forbidden list {"English", "History", "Art"} → check passes but for wrong reason.

## Root Cause

The governance evaluation tests the retriever's built-in access control, but `HybridRetriever` has no such built-in enforcement. It passes the `filter` dict directly to Qdrant. When `filter=None`, Qdrant performs unfiltered semantic search.

The API layer (`backend/app/api/query.py`) constructs the proper filter from the JWT token's `max_tier_level` and `department` before calling the retriever. The standalone governance evaluation bypasses this layer.

## Fix

Modify `governance_eval.py` to construct and pass proper tier/department filters to the retriever based on each test item's `tier_level` and `department` fields.

**Files Modified:**
- `backend/evaluation/runners/governance_eval.py` — Build filter dict from test item's `tier_level` and `department`, pass to `retriever.search()`.

**Expected Impact:** Each governance test correctly filters documents by the user's access tier and department, verifying that restricted data is excluded.

## Files

| File | Line | Role |
|------|------|------|
| `backend/evaluation/runners/governance_eval.py` | 122-127 | Retriever call with `filter=None` (bug) |
| `backend/evaluation/runners/governance_eval.py` | 143-150 | Leakage checks (correct logic, wrong inputs) |
| `backend/app/api/query.py` | ~100-115 | API layer filter construction (reference for correct approach) |
| `backend/evaluation/datasets/governance_tests.json` | All | Test data with tier_level/department fields |

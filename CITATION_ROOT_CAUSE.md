# Citation Failure — Root Cause Analysis

## Classification

**Configuration Issue** (same root cause as Grounding): Default `GENERATION_MODEL` set to `ollama/llama2` which is not available.

## Evidence

1. Citation flow depends on `GenerationService.generate_answer()` which produces both answer text and enriched citations.
2. With no working LLM, `extract_citations()` receives fallback text `"Information not found in the university knowledge base."` which contains no `[Source X]` markers.
3. `grounding.py:278` — Since no explicit citations found, falls back to **implicit citation via word overlap**.
4. `grounding.py:288` — Implicit citation threshold requires `coverage > 0.35` (35% word overlap between answer and source).
5. The fallback answer `"Information not found in the university knowledge base."` has zero word overlap with source content about admissions/attendance/academics → coverage is 0% → no implicit citations.
6. `citation_eval.py:155-173` — Citation accuracy checks require at least 1 citation. Zero citations → `total_citations = 0` → accuracy = `0%`.
7. Runtime test with `ollama/gemma3:4b` confirms citations ARE generated when a working model is used:
   ```
   Answer contains [Source 1]
   Citations: [{document_name, page_number, section_heading, content_snippet, relevance_score}]
   ```

## Execution Path

```
LLM completion [FAILS — model not found]
  → Fallback text: "Information not found in the university knowledge base."
  → extract_citations(answer, sources)
    → Regex [Source X] search: no matches
    → Implicit word overlap: 0% coverage (fallback text unrelated to academic content)
    → No citations generated
  → citation_eval.py: receives empty citations list
  → total_citations = 0 → accuracy = 0.0%
```

## Fix

Same as Grounding: configure a working LLM model.

## Verification

With `ollama/gemma3:4b`:
- LLM output includes `[Source X]` markers (abides by prompt instruction)
- `extract_citations()` parses markers → generates enriched citations
- Citation metadata (`document_name`, `page_number`, `section_heading`) taken directly from source dicts via `dict(source)` → exact match with context
- `citation_eval.py` exact-match check passes for each citation

## Files

| File | Function/Line | Role |
|------|--------------|------|
| `backend/app/generation/grounding.py` | `extract_citations()` (L241-328) | Citation extraction |
| `backend/app/generation/grounding.py` | L265-266 | `[Source X]` regex pattern |
| `backend/app/generation/grounding.py` | L278-289 | Implicit citation fallback |
| `backend/app/generation/grounding.py` | L321-326 | Citation enrichment (dict copy) |
| `backend/evaluation/runners/citation_eval.py` | L155-173 | Citation accuracy check |

# PHASE0_DATASET_ENGINEERING.md

## Purpose
Define a reusable, version‑controlled schema for evaluation question sets and provide guidelines for creating, reviewing, and expanding the datasets used by the CampusAtlas evaluation framework.

## JSON Schema
Each dataset file (e.g., `evaluation/datasets/admissions.json`) contains a JSON array of question objects. The schema is:

```json
{
  "question_id": "string (uuid)",
  "question": "string",
  "gold_doc_ids": ["string (uuid)", ...],
  "metadata_filters": {
    "department": "string|null",
    "semester": "string|null",
    "document_type": "string|null"
  },
  "expected_snippets": [   // optional, for citation‑accuracy validation
    {
      "doc_id": "string",
      "text_fragment": "string",
      "offset_start": int,
      "offset_end": int
    }
  ],
  "difficulty": "easy|medium|hard",   // optional, for stratified analysis
  "category": "string",                // optional, free‑form tag (e.g., "policy", "procedure")
  "notes": "string"                    // optional, reviewer comments
}
```

### Field Descriptions
| Field | Type | Required? | Description |
|-------|------|-----------|-------------|
| `question_id` | string (UUID) | ✅ | Unique identifier for the question; enables tracking across versions. |
| `question` | string | ✅ | The natural‑language question as it would be posed to the RAG system. |
| `gold_doc_ids` | array of strings (UUID) | ✅ | Set of document identifiers that **fully** answer the question. Used for Recall@K, MRR, nDCG, MAP. |
| `metadata_filters` | object | ❌ | Optional filters to test metadata‑aware retrieval. Keys correspond to known metadata fields in the ingestion pipeline. |
| `expected_snippets` | array of objects | ❌ | If provided, used for citation‑accuracy: each snippet must be found verbatim (or within a small tolerance) in the retrieved chunk associated with `doc_id`. |
| `difficulty` | string (`easy`, `medium`, `hard`) | ❌ | Enables stratified reporting (e.g., recall by difficulty). |
| `category` | string | ❌ | Free‑form tag for grouping questions by topic (e.g., "admission_policy", "tuition_fees"). |
| `notes` | string | ❌ | Free‑form field for reviewer remarks, ambiguities, or version notes. |

### Dataset File Naming Convention
- Use lower‑case, singular nouns matching the domain: `admissions.json`, `attendance.json`, etc.
- If a domain splits further, use hyphens: `financial_aid_scholarships.json`.
- All files must reside under `evaluation/datasets/`.

## Creation Workflow
1. **Source Collection**  
   - Gather source documents from the university knowledge base (handbook, syllabi, policy PDFs).  
   - Record each document’s UUID from the ingestion pipeline (available in the `documents` table or via the `/documents` endpoint).

2. **Question Authoring**  
   - For each source document, write 1‑3 questions that can be answered **solely** from that document.  
   - Avoid questions requiring external knowledge or inference across multiple documents unless those documents are all listed in `gold_doc_ids`.

3. **Metadata Annotation**  
   - Determine relevant metadata values (e.g., department = "Computer Science", semester = "Fall 2024", document_type = "syllabus").  
   - Populate `metadata_filters`; set to `null` if not applicable.

4. **Snippet Annotation (Optional)**  
   - Highlight the exact text span that answers the question.  
   - Record `doc_id`, the exact `text_fragment`, and character offsets (`offset_start` inclusive, `offset_end` exclusive) within the **original document text** (not the chunked version).  
   - Offsets enable citation‑accuracy validation even if the chunking strategy changes.

5. **Difficulty Tagging (Optional)**  
   - Assign `easy`, `medium`, or `hard` based on lexical complexity, required reasoning steps, or ambiguity.

6. **Review Process**  
   - A second SME reviews each question for correctness, clarity, and completeness of `gold_doc_ids`.  
   - Reviewer may add notes, adjust difficulty, or tag category.

7. **Version Control**  
   - Add the JSON file to Git.  
   - If the file exceeds 100 KB, enable Git LFS for that path (`git lfs track "evaluation/datasets/*.json"`).

## Maintenance Guidelines
- **Immutability**: Once a question is released in a baseline dataset, its `question_id` and `gold_doc_ids` should not change. To correct an error, add a new question with a new ID and deprecate the old one via a `deprecated: true` flag (optional).  
- **Periodic Expansion**: Aim to add ~20–30 new questions per domain per sprint to keep the evaluation suite robust.  
- **Balanced Coverage**: Ensure each metadata facet (department, semester, document_type) is represented across the dataset to enable filtered evaluation.  
- **Automated Validation**: Include a CI step that runs `python -m json.tool` on each JSON file to catch syntax errors.  
- **Documentation**: Keep this file (`PHASE0_DATASET_ENGINEERING.md`) alongside the datasets; update it if the schema evolves.

## Example Entry
```json
{
  "question_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "question": "What is the deadline for submitting a tuition reimbursement request for the Fall 2024 semester?",
  "gold_doc_ids": [
    "8f1c2b4a-1d3e-4f6a-8b9c-0d1e2f3a4b5c",
    "a1b2c3d4-e5f6-7890-g1h2-i3j4k5l6m7n8"
  ],
  "metadata_filters": {
    "department": "Finance",
    "semester": "Fall 2024",
    "document_type": "policy"
  },
  "expected_snippets": [
    {
      "doc_id": "8f1c2b4a-1d3e-4f6a-8b9c-0d1e2f3a4b5c",
      "text_fragment": "Requests must be submitted no later than October 15, 2024.",
      "offset_start": 142,
      "offset_end": 176
    }
  ],
  "difficulty": "medium",
  "category": "tuition_policy",
  "notes": "Verified against the Finance Office policy PDF v2.3."
}
```

By adhering to this schema and workflow, the evaluation datasets remain **consistent, reproducible, and extensible**, enabling reliable measurement of retrieval and generation quality across iterations of the CampusAtlas RAG system.
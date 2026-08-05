# Atlas Learn — Backend API Specification (for the study capabilities not yet built)

**Status:** Proposed contract. Nothing here exists in the backend yet.
**Author of record:** Frontend (so the Learn UI can be built against a stable contract).
**Guiding constraints (must hold, inherited from the platform):** every generated study item is
**grounded** in the governed corpus and **cited**; requests are **institution-scoped**; nothing
bypasses governance; outputs are **verifiable**, never fabricated confidence.

This document specifies the endpoints Atlas Learn needs beyond what `/chat` already provides. The
frontend already ships the **grounded** part of Learn (concept explanation via `mode=explain`,
plain-language via `mode=simplify`, cited and verifiable). What follows is the contract for the parts
that require new backend work: **quiz generation, flashcards, and a queryable concept/prerequisite
graph.**

---

## 0. Why these need the backend (not the client)

The frontend deliberately does **not** generate quizzes or flashcards from the LLM in the browser.
Doing so would produce study items with no citation-verification pass and no governance guarantee —
the opposite of the product's promise. A question like *"which of these is the correct attendance
threshold"* is only trustworthy if the correct answer and the distractors are **derived from and
checkable against governed sources**. That verification is a backend responsibility, mirroring the
existing grounded-generation + citation-verification pipeline.

Likewise, a **prerequisite/concept graph** exists internally (`KnowledgeGraphEdge`,
`EvidenceGraphService`) purely as a retrieval enhancement. Exposing it to learners requires a
**read API** with its own authorization, shaping, and scoping — it is not safe to surface the raw
internal edges.

---

## 1. `POST /api/v1/learn/quiz` — generate a grounded quiz

Generate N questions about a concept or document scope, each with a correct answer, distractors, and
the **citations that justify the correct answer**. The pipeline must run the same grounding +
citation-verification as generation; any question whose answer cannot be grounded is dropped, not
guessed.

**Request**
```jsonc
{
  "institution_id": "uuid",            // required, scopes retrieval (as in /chat)
  "topic": "academic probation",       // OR "document_id"/"document_version_id" to scope to a doc
  "document_id": "uuid | null",
  "count": 5,                          // 1–20
  "difficulty": "intro | standard | advanced",
  "question_types": ["single_choice", "true_false"],  // subset
  "language": "en | hi | hinglish"
}
```

**Response**
```jsonc
{
  "topic": "academic probation",
  "language": "en",
  "questions": [
    {
      "id": "uuid",
      "type": "single_choice",
      "prompt": "What CGPA places a student on academic probation?",
      "options": [
        { "id": "a", "text": "Below 5.0" },
        { "id": "b", "text": "Below 4.0" }
      ],
      "correct_option_ids": ["a"],
      "explanation": "The Academic Standing Policy states … [1]",
      "citations": [ /* same CitationSchema as /chat */ ],
      "grounding_score": 1.0
    }
  ],
  "refused_count": 0,                  // questions the pipeline declined to fabricate
  "provider": "…", "model": "…", "prompt_version": "…"
}
```

**Non-negotiables:** `correct_option_ids` and every option must be justifiable from `citations`;
`grounding_score` per question; distractors must be plausible-but-wrong statements *drawn from the
corpus space*, never invented facts. If fewer than `count` questions can be grounded, return what is
grounded and report `refused_count` — never pad with ungrounded items.

**Errors:** `422` bad shape; `503` generation disabled; `200` with empty `questions` + a reason when
the topic isn't in the governed corpus (the "not in the record" study case).

---

## 2. `POST /api/v1/learn/flashcards` — generate grounded flashcards

Front/back study cards derived from governed sources, each citing its source.

**Request**
```jsonc
{
  "institution_id": "uuid",
  "topic": "attendance policy",
  "document_id": "uuid | null",
  "count": 10,
  "language": "en | hi | hinglish"
}
```

**Response**
```jsonc
{
  "topic": "attendance policy",
  "cards": [
    {
      "id": "uuid",
      "front": "Minimum attendance per component?",
      "back": "75% [1]",
      "citations": [ /* CitationSchema */ ],
      "grounding_score": 1.0
    }
  ],
  "refused_count": 0
}
```

Same grounding/citation guarantees as §1. The frontend already has the review UX shape (durable,
client-persisted study sets); it only needs this generator.

---

## 3. `GET /api/v1/learn/concepts/{conceptId}/graph` — queryable concept graph

Expose the internal knowledge graph as a **read-only, scoped** concept graph so learners can see how
a concept relates to prerequisites and related material.

**Request:** path `conceptId` (or `?topic=` to resolve by name); query `institution_id`, optional
`depth` (1–3), optional `relationship_types` filter.

**Response**
```jsonc
{
  "root": { "id": "uuid", "label": "Academic probation", "type": "concept" },
  "nodes": [
    { "id": "uuid", "label": "CGPA", "type": "concept" },
    { "id": "uuid", "label": "Academic Standing Policy", "type": "document" }
  ],
  "edges": [
    { "source": "uuid", "target": "uuid", "relationship_type": "prerequisite_of" },
    { "source": "uuid", "target": "uuid", "relationship_type": "defined_in" }
  ]
}
```

**Requirements:** node/edge set must be institution-scoped and governance-aware (never surface edges
into retired/draft material to a learner); `type` distinguishes concepts from documents; the frontend
will render this with the monoline node-link language from the design system (with a data-table
fallback for accessibility). Provide a text summary field for screen-reader users.

---

## 4. `POST /api/v1/learn/path` — a grounded study path (optional, later)

Given a goal concept, return an ordered list of prerequisite concepts to study first (a topological
walk over the prerequisite graph), each linkable to a §1/§2/explain resource.

```jsonc
{ "institution_id": "uuid", "goal": "research grant eligibility" }
→ { "goal": "…", "steps": [ { "concept_id": "uuid", "label": "…", "reason": "prerequisite" } ] }
```

---

## 5. What the frontend already provides (no backend change needed)

- **Concept explanation** — `POST /chat` with `mode=explain` (shipped in Atlas Learn).
- **Plain-language** — `mode=simplify` (shipped).
- **Studied-concepts record**, **grounding coverage**, **citations/Evidence Rail**, **copy-as-citation**
  — all reused from the answer stack.
- **Review/quiz-taking UX, flashcard review, graph visualization** — the frontend can build these
  immediately once §1–§3 exist; they are UI over these contracts.

## 6. Acceptance criteria for the backend work

1. Every study item is grounded and cited; ungrounded items are dropped, never fabricated.
2. All endpoints are institution-scoped and governance-preserving (no retired/draft leakage).
3. Responses reuse the existing `CitationSchema` so the frontend's trust furniture works unchanged.
4. `503` when generation is disabled; empty-with-reason when a topic isn't in the governed corpus.
5. Evaluated by the Phase 9 platform (a quiz-correctness / citation-validity metric) before shipping.

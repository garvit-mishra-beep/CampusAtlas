# ADR-001 — Retrieval-first: the LLM is never the source of truth

**Status:** Accepted

## Context

CampusAtlas answers questions about official university policy, where a
confident-but-wrong answer is worse than no answer. General LLMs answer from
parametric (training) knowledge, which is unattributable, potentially stale, and
prone to hallucination. For an institutional system, knowledge must belong to
the university and be verifiable against official documents.

## Decision

Knowledge always comes from retrieved institutional documents; the language
model only synthesizes an answer from context passed to it at request time. The
canonical flow is:

```
Question → Retrieve → Rank → Verify → Generate → Ground → Cite → Return
```

When no supporting evidence is found, the system returns
"Information not found in the university knowledge base." rather than inventing
an answer. Trust is prioritized over fluency.

## Consequences

- Answer quality is bounded by retrieval quality (see [ADR-003](ADR-003-hybrid-retrieval.md))
  and by corpus coverage — a retrieval miss must fail closed, not fall back to
  the model's own knowledge.
- Every architectural change must be measurable against this contract, which is
  why evaluation is treated as a production feature ([ADR-004](ADR-004-evaluation-first.md)).
- Prompt construction must not invite the model to use outside knowledge; input
  sanitization and grounding are secondary and primary defenses respectively.
- Enables tier/department access control at the retrieval layer: the model never
  sees documents the user isn't entitled to.

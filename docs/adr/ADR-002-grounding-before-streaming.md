# ADR-002 — Ground the full answer before streaming

**Status:** Accepted

## Context

Token-by-token streaming improves perceived latency, but streaming raw LLM
output means ungrounded — possibly hallucinated — text reaches the user before
any verification runs. Under [ADR-001](ADR-001-retrieval-first.md), showing
unverified claims, even briefly, is unacceptable for institutional answers.

## Decision

Grounding happens on the complete answer, before anything is shown. The
generation service buffers the full LLM output, verifies it against the
retrieved sources, drops unsupported sentences, then emits the grounded result
(currently as sentence-level chunks) followed by citations and confidence. We
accept higher time-to-first-token in exchange for never surfacing ungrounded
text.

## Consequences

- "Streaming" is post-generation chunking, not incremental token delivery. This
  must be described accurately to clients and not marketed as token streaming.
- Time-to-first-token equals full generation time; acceptable for V1's answer
  lengths, revisit if latency becomes a UX problem.
- Grounding quality is therefore critical. The current verifier is **lexical**
  (string-similarity + word overlap), which is a known weakness tracked as
  **P1-3** in `../../DEFECT_REGISTER.md`; moving to semantic/NLI grounding is a
  planned follow-up and does not change this decision.
- Confidence is derived post-hoc from the grounded vs. raw answer; its current
  heuristic is also tracked under P1-3.

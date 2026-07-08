# Architecture Decision Records (ADRs)

An ADR captures **why** a significant design choice was made — the context, the
decision, and its consequences — so the rationale isn't lost in chat logs or
sprint reports. Code explains *what*; ADRs explain *why*.

## Format

Each ADR uses: **Status**, **Context**, **Decision**, **Consequences**
(including known trade-offs and debt). Status is one of
`Proposed | Accepted | Superseded by ADR-NNN | Deprecated`.

## Index

| ADR | Title | Status |
| --- | --- | --- |
| [ADR-001](ADR-001-retrieval-first.md) | Retrieval-first: the LLM is never the source of truth | Accepted |
| [ADR-002](ADR-002-grounding-before-streaming.md) | Ground the full answer before streaming | Accepted |
| [ADR-003](ADR-003-hybrid-retrieval.md) | Hybrid retrieval (dense + sparse + RRF + rerank) | Accepted |
| [ADR-004](ADR-004-evaluation-first.md) | Evaluation is a production feature | Accepted |

## Conventions

- Number sequentially, never renumber. Supersede rather than delete.
- One decision per ADR. Keep them short.
- Link consequences to tracked defects in `../../DEFECT_REGISTER.md` where the
  current implementation carries known debt.

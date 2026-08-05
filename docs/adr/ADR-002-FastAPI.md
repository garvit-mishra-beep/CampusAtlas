# ADR-002: FastAPI as the API Framework

**Status:** Accepted
**Related:** `03_ARCHITECTURE.md` §Component Responsibilities

## Context

The API layer orchestrates multiple I/O-bound calls per request (embedding, vector search, reranking, generation). This project is also built largely through AI coding agents (Claude Code) rather than hand-written line by line, which is a real, if unconventional, factor in framework choice.

## Decision

Use FastAPI (Python, async-native).

## Alternatives Considered

**Litestar.** Measurably faster in benchmarks, cleaner dependency-injection system.
**Rejected because:** smaller ecosystem and less training-data/documentation coverage. Since much of this codebase is written by an AI coding agent rather than by hand, a framework with deeper community documentation and more worked examples reduces the odds of the agent hallucinating an API that doesn't exist — a real engineering-velocity factor specific to how this project is built, not a generic preference.

**Django + Django REST Framework.** Mature, batteries-included.
**Rejected because:** Django's synchronous-first ORM fits poorly with a request path that makes multiple sequential I/O-bound calls (embedding → search → rerank → generation). FastAPI's native async matches this workload without fighting the framework.

## Consequences

* All retrieval/generation service calls in the request path should be `async def`, not wrapped sync calls, to actually realize the benefit of this choice.
* If the project's build process later shifts away from heavy AI-agent authorship, the Litestar tradeoff should be revisited — the rationale above is explicitly tied to a specific circumstance, not a permanent judgment about the framework.

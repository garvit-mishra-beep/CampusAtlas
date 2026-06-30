# Instructions for AI Coding Agents (CLAUDE.md)

Welcome, agent. When working on the SLM codebase, you must adhere strictly to these rules.

## 1. Repository Directory Structure
- `backend/`: FastAPI core REST server, routers, database repository abstractions.
- `frontend/`: Next.js 14 client, state logic (Zustand), UI primitives.
- `ingestion/`: Temporal.io workflow definitions and document parsing workers.
- `infra/`: AWS ECS task definitions, Nginx setups, Qdrant cluster manifests.

## 2. Critical Constraints
- **The Golden Rule**: Grounding logic is absolute. Ungrounded answers must return the exact string:
  `"Information not found in the university knowledge base."`
  Do not rewrite, truncate, or dynamically generate alternative responses.
- **No Agent Frameworks**: Banned dependencies include LangChain and LangGraph. Ensure all prompt formatting, LiteLLM integrations, and pipeline logic use raw SDK calls.
- **Protected Files**: Do not modify db migrations in `backend/migrations/` or prompt contracts in `PROMPTS.md` without explicit permission.

## 3. Coding Style
Ensure all Python code uses strict type hints and complies with formatting rules defined in [CONVENTIONS.md](CONVENTIONS.md).

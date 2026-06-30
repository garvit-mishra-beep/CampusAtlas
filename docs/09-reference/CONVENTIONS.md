# Coding Conventions

## 1. Code Style
- **Python**:
  - Enforced using `ruff` and `black`.
  - Type hints are mandatory on all function declarations.
  - Async/await should be used on all standard HTTP routing paths.
- **TypeScript**:
  - Enforced using `eslint` and `prettier`.
  - Project configuration requires `strict: true`.

## 2. Naming Conventions
- **Qdrant Collections**: Lowercase snake_case, versioned. Example: `university_knowledge_v1`.
- **Temporal Task Queues**: Uppercase snake_case. Example: `INGESTION_TASK_QUEUE`.
- **Relational Tables**: Lowercase plural snake_case. Example: `usage_events`.

## 3. Commit Guidelines
Commits must follow the Conventional Commits specification:
`feat(ingestion): add unstructured pptx parser support`
`fix(auth): sanitize filepath inputs against path traversal`

## 4. Branch Management
- Development happens on `main`.
- Feature branches branch from `main` as `feature/description` and merge via PRs.

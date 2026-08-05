# Contributing to CampusAtlas

Thank you for contributing to **CampusAtlas**! This document outlines coding conventions, git workflow, and testing requirements to help maintain repository quality.

---

## 1. Code Quality Guidelines

We use pre-commit hooks and automated CI actions to enforce static checks and tests.

### Python Code Style
- Code must format cleanly via `black` and `ruff`.
- Line lengths are capped at **88** characters.
- strict type hints are required on all new modules and function definitions (`mypy --strict`).

### TypeScript Code Style
- Enforce strict typing in all React/Next.js components.
- Run `npm run lint` and `npm run type-check` before proposing changes.

### Pre-commit Integration
Install Git hooks to format and lint automatically before committing:
```bash
pre-commit install
```

---

## 2. Git Workflow & Branches

1. Branch out from `main`:
   - Feature branch name pattern: `feature/your-feature-name`
   - Bug fix branch name pattern: `fix/your-fix-name`
2. Submit code changes using a Pull Request (PR) referencing a related Github issue.
3. Your branch must pass all automated CI verification checks (lint, format, test, build) before merging.

### Commit Guidelines
We enforce the **Conventional Commits** specification. Commit messages must be structured as follows:

```text
<type>(<scope>): <short description>
```

Types list:
- `feat`: A new feature
- `fix`: A bug fix
- `docs`: Documentation edits only
- `style`: Changes that do not affect the meaning of the code (formatting, white-space)
- `refactor`: A code change that neither fixes a bug nor adds a feature
- `test`: Adding missing tests or correcting existing tests
- `chore`: Updates to build scripts, dependencies, or tool configurations

Examples:
* `feat(retrieval): implement dense vector search routing`
* `fix(auth): correct token signature expiration validation`
* `docs(api): add circular upload endpoint specification`

---

## 3. Running Verification Tests

Run the backend check script to verify code quality locally:
```bash
./scripts/check.sh
```

To run pytest suites manually:
```bash
cd backend
pytest -v
```

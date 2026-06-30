# Contributing Guidelines

Thank you for contributing to SLM!

## 1. Pull Request Flow
1. Branch from `main` using descriptive names (`feature/xxx`).
2. Implement your changes and verify coverage.
3. Run prompt regression tests:
   `python scripts/evaluate_prompts.py`
4. Submit PR and request review from module owners.

## 2. Required Checks
All PRs must pass:
- `black` and `ruff` lint checks.
- Zero type errors on `mypy` evaluations.
- Passing unit test suite.

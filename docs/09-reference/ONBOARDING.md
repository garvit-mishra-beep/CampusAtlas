# Engineering Onboarding Guide

Welcome to the SLM engineering team! Follow this guide to ramp up.

## 1. Required Reading List
Please review the system specifications in this order before modifying files:
1. [PROJECT_CONTEXT.md](../01-product/PROJECT_CONTEXT.md): Core vision and rules.
2. [PRD.md](../01-product/PRD.md): Product scope.
3. [TECH_SPEC.md](../02-architecture/TECH_SPEC.md): System architecture.
4. [ENV.md](../04-operations/ENV.md): Environment configs.
5. [SETUP.md](../04-operations/SETUP.md): Run the app locally.

## 2. First-Issue Contribution Guide
- Search the issue tracker for `good-first-issue` tags.
- Verify that your updates run without breaking lint rules:
  `black . && ruff check .`
- Add unit tests for any new chunker routines in `backend/tests/unit`.

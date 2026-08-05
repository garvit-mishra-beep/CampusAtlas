#!/usr/bin/env bash
# Run every quality gate locally (mirrors CI). Assumes:
#   backend:  a venv with `pip install -e "backend[dev]"`
#   frontend: `npm ci` has been run in frontend/
# Usage: scripts/check.sh
set -euo pipefail

cd "$(dirname "$0")/.."

echo "== backend: ruff =="   && (cd backend && ruff check .)
echo "== backend: black =="  && (cd backend && black --check .)
echo "== backend: mypy =="   && (cd backend && mypy app)
echo "== backend: pytest ==" && (cd backend && pytest)

echo "== frontend: prettier ==" && (cd frontend && npm run format:check)
echo "== frontend: eslint =="   && (cd frontend && npm run lint)
echo "== frontend: types =="    && (cd frontend && npm run typecheck)

echo "All checks passed."

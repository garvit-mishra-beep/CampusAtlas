#!/usr/bin/env bash
# CampusAtlas — post-deploy smoke tests (Phase 11 brief §15, §19).
# Verifies the operational endpoints respond before a release is promoted.
#   Usage: ./scripts/smoke_test.sh https://api.example.edu
set -euo pipefail

BASE="${1:-http://localhost:8000}"
fail=0
for path in /health/live /health/startup /version /build /status; do
  code="$(curl -fsS -o /dev/null -w '%{http_code}' "${BASE}${path}" || echo 000)"
  if [ "${code}" = "200" ]; then
    echo "  ok   ${path} (${code})"
  else
    echo "  FAIL ${path} (${code})"
    fail=1
  fi
done
# Readiness may legitimately be 503 while dependencies warm up; report only.
ready="$(curl -s -o /dev/null -w '%{http_code}' "${BASE}/health/ready" || echo 000)"
echo "  info /health/ready (${ready})"

[ "${fail}" = "0" ] && echo "smoke OK" || { echo "smoke FAILED"; exit 1; }

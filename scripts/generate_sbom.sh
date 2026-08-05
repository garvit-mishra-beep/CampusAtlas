#!/usr/bin/env bash
# CampusAtlas — SBOM generation (Phase 11 brief §16).
# Produces a CycloneDX software bill of materials for the installed environment.
#   Usage: ./scripts/generate_sbom.sh [output.json]
set -euo pipefail

OUT="${1:-sbom.json}"
python -m pip install --quiet cyclonedx-bom >/dev/null
cyclonedx-py environment -o "${OUT}"
echo "SBOM written: ${OUT}"

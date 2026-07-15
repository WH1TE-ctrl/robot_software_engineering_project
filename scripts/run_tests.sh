#!/usr/bin/env bash
set -euo pipefail

# Run this script inside Ubuntu WSL, not Windows PowerShell.
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

if [ ! -d "tests" ]; then
  echo "[run_tests] tests/ is not generated yet."
  echo "[run_tests] Unit tests will be added from stage 3 onward."
  exit 2
fi

python -m pytest tests

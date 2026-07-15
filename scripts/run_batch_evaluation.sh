#!/usr/bin/env bash
set -euo pipefail

# Run this script inside Ubuntu WSL, not Windows PowerShell.
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

if [ ! -f "tests/run_30_trials.py" ]; then
  echo "[run_batch_evaluation] tests/run_30_trials.py is not generated yet."
  echo "[run_batch_evaluation] Batch evaluation will be added in stage 12."
  exit 2
fi

python tests/run_30_trials.py \
  --env mock \
  --config project3_kick_control/configs/batch_test.yaml \
  --trials 30

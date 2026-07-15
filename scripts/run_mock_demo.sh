#!/usr/bin/env bash
set -euo pipefail

# Run this script inside Ubuntu WSL, not Windows PowerShell.
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

if [ ! -f "project3_kick_control/main.py" ]; then
  echo "[run_mock_demo] project3_kick_control/main.py is not generated yet."
  echo "[run_mock_demo] This script will become runnable after stage 5."
  exit 2
fi

python -m project3_kick_control.main \
  --env mock \
  --config project3_kick_control/configs/default_kick.yaml

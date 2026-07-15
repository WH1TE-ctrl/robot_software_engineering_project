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
  echo "[run_mujoco_demo] project3_kick_control/main.py is not generated yet."
  echo "[run_mujoco_demo] This script will become runnable after stage 14."
  exit 2
fi

export MUJOCO_GL="${MUJOCO_GL:-egl}"

python -m project3_kick_control.main \
  --env mujoco \
  --config project3_kick_control/configs/mujoco_kick.yaml

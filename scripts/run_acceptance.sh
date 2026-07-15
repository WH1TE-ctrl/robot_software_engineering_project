#!/usr/bin/env bash
# Run inside Ubuntu WSL. If you see "pipefail: invalid option name", run: dos2unix scripts/*.sh
set -euo pipefail

# Run full stage-15 acceptance checks inside Ubuntu WSL.
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

export MUJOCO_GL="${MUJOCO_GL:-egl}"

echo "[acceptance] Unit + integration tests"
python -m pytest tests/unit tests/integration -v --tb=short

echo "[acceptance] Mock batch (30 trials)"
python tests/run_30_trials.py \
  --env mock \
  --config project3_kick_control/configs/batch_test.yaml \
  --trials 30

echo "[acceptance] MuJoCo placeholder batch (30 trials)"
python tests/run_30_trials.py \
  --env mujoco \
  --config project3_kick_control/configs/mujoco_kick.yaml \
  --trials 30

echo "[acceptance] MuJoCo missing-model batch (3 trials, expect failures logged)"
python tests/run_30_trials.py \
  --env mujoco \
  --config project3_kick_control/configs/default_kick.yaml \
  --trials 3

echo "[acceptance] Completed. See outputs/reports/summary.json and docs/acceptance_report.md"

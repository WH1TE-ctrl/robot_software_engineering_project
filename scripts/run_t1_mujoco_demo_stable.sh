#!/usr/bin/env bash
# Run T1 MuJoCo kick demo with stability-tuned config.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

export MUJOCO_GL="${MUJOCO_GL:-egl}"

python -m project3_kick_control.main \
  --env mujoco \
  --config project3_kick_control/configs/t1_kick_stable.yaml \
  --video-output outputs/videos/t1_kick_stable.mp4 \
  --output outputs/reports/t1_kick_stable_evaluation.json

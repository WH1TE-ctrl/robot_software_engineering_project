#!/usr/bin/env bash
# T1 kick demo on M-Field soccer arena (project field scene + stable controller).
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

if ! compgen -G "project3_kick_control/models/booster_t1/assets/*.stl" > /dev/null; then
  echo "[run_t1_field_demo] Mesh assets missing. Running setup_t1_assets.sh ..."
  bash scripts/setup_t1_assets.sh
fi

export MUJOCO_GL="${MUJOCO_GL:-egl}"

python -m project3_kick_control.main \
  --env mujoco \
  --config project3_kick_control/configs/t1_kick_field.yaml \
  --video-output outputs/videos/t1_kick_field_demo.mp4 \
  --output outputs/reports/t1_kick_field_evaluation.json

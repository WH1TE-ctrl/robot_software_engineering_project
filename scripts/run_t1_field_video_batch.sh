#!/usr/bin/env bash
# Render 10 T1 field kick videos (6-8s each, random aim in goal).
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

if ! compgen -G "project3_kick_control/models/booster_t1/assets/*.stl" > /dev/null; then
  echo "[run_t1_field_video_batch] Mesh assets missing. Running setup_t1_assets.sh ..."
  bash scripts/setup_t1_assets.sh
fi

export MUJOCO_GL="${MUJOCO_GL:-egl}"

python scripts/run_t1_field_video_batch.py \
  --config project3_kick_control/configs/t1_kick_field.yaml \
  --count 10 \
  --seed-start 42 \
  --min-sec 6.0 \
  --max-sec 8.0 \
  --output-dir outputs/videos/field_batch

echo "[run_t1_field_video_batch] Videos: outputs/videos/field_batch/t1_kick_field_01.mp4 ... _10.mp4"

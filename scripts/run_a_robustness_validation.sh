#!/usr/bin/env bash
# A 优化方向验证：全身协同 + 扰动泛化 + chip 弹道（单元测试 + T1 stable 批量）
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate

echo "== [A1/A2] pytest: kick targets / chip / aim =="
python -m pytest tests/unit/test_t1_kick_targets.py tests/unit/test_chip_kick.py tests/unit/test_kick_aim.py -q

echo "== [A2] T1 stable batch (30 trials, ball_position_noise_xy from yaml) =="
export MUJOCO_GL="${MUJOCO_GL:-egl}"
python scripts/run_t1_stable_batch.py --trials 30

echo "== Done. See outputs/t1_stable_batch_summary.json =="

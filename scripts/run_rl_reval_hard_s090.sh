#!/usr/bin/env bash
# Re-evaluate residual PPO on updated hard Mock baseline (strength=0.90).
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"
source .venv/bin/activate

export RL_CONFIG="project3_kick_control/configs/residual_kick_hard.yaml"
export RL_OUTPUT_DIR="outputs/rl_hard"
export RL_EVAL_OUTPUT="outputs/rl_hard/evaluation_report.json"

mkdir -p outputs/rl_hard

echo "=== [1/5] Install RL dependencies ==="
pip install -r requirements-rl.txt -q

echo "=== [2/5] Rule baseline (strength=0.90) ==="
bash scripts/run_rl_eval.sh
cp -f outputs/rl_hard/evaluation_report.json outputs/rl_hard/evaluation_report_baseline_s090.json

echo "=== [3/5] PPO training (100k timesteps) ==="
bash scripts/run_rl_train.sh

echo "=== [4/5] Residual policy evaluation ==="
bash scripts/run_rl_eval.sh outputs/rl_hard/residual_kick_policy.zip
cp -f outputs/rl_hard/evaluation_report.json outputs/rl_hard/evaluation_report_residual_s090.json

echo "=== [5/5] Comparison report ==="
python -m project3_kick_control.rl.compare_reports \
  --baseline outputs/rl_hard/evaluation_report_baseline_s090.json \
  --residual outputs/rl_hard/evaluation_report_residual_s090.json \
  --config "$RL_CONFIG" \
  --output docs/rl_after_goal_tuning_report.md

echo "=== DONE ==="

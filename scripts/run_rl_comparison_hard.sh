#!/usr/bin/env bash
# Hard Mock RL baseline vs residual comparison (phase 16 route A).
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"
source .venv/bin/activate

CONFIG="${RL_CONFIG:-project3_kick_control/configs/residual_kick_hard.yaml}"
OUTPUT_DIR="${RL_OUTPUT_DIR:-outputs/rl_hard}"
REPORT="${RL_REPORT:-docs/rl_comparison_report.md}"

echo "=== Config: $CONFIG ==="
echo "=== Output: $OUTPUT_DIR ==="

echo "=== [1/6] Install RL dependencies ==="
pip install -r requirements-rl.txt -q
python -c "import gymnasium, stable_baselines3, torch; print('OK', gymnasium.__version__, stable_baselines3.__version__, torch.__version__)"

echo "=== [2/6] RL tests ==="
python -m pytest tests/unit/test_residual_policy.py tests/unit/test_rl_reward.py tests/unit/test_residual_kick_controller.py tests/integration/test_rl_env.py -q

echo "=== [3/6] Baseline evaluation ==="
python -m project3_kick_control.rl.evaluate_policy \
  --config "$CONFIG" \
  --episodes 30 \
  --output "$OUTPUT_DIR/evaluation_report_baseline.json"
cp -f "$OUTPUT_DIR/evaluation_report_baseline.json" "$OUTPUT_DIR/evaluation_report.json"

echo "=== [4/6] PPO training (100k timesteps) ==="
python -m project3_kick_control.rl.train_ppo \
  --config "$CONFIG" \
  --output-dir "$OUTPUT_DIR"

echo "=== [5/6] Residual policy evaluation ==="
python -m project3_kick_control.rl.evaluate_policy \
  --config "$CONFIG" \
  --policy "$OUTPUT_DIR/residual_kick_policy.zip" \
  --episodes 30 \
  --output "$OUTPUT_DIR/evaluation_report_residual.json"

echo "=== [6/6] Comparison report ==="
python -m project3_kick_control.rl.compare_reports \
  --baseline "$OUTPUT_DIR/evaluation_report_baseline.json" \
  --residual "$OUTPUT_DIR/evaluation_report_residual.json" \
  --config "$CONFIG" \
  --output "$REPORT"

echo "=== DONE ==="

#!/usr/bin/env bash
# Full RL baseline vs residual comparison pipeline.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"
source .venv/bin/activate

echo "=== [1/6] Install RL dependencies ==="
pip install -r requirements-rl.txt -q
python -c "import gymnasium, stable_baselines3, torch; print('OK', gymnasium.__version__, stable_baselines3.__version__, torch.__version__)"

echo "=== [2/6] RL tests ==="
python -m pytest tests/unit/test_residual_policy.py tests/unit/test_rl_reward.py tests/unit/test_residual_kick_controller.py tests/integration/test_rl_env.py -q

echo "=== [3/6] Baseline evaluation ==="
python -m project3_kick_control.rl.evaluate_policy \
  --config project3_kick_control/configs/residual_kick.yaml \
  --episodes 30 \
  --output outputs/rl/evaluation_report_baseline.json
cp -f outputs/rl/evaluation_report_baseline.json outputs/rl/evaluation_report.json

echo "=== [4/6] PPO training ==="
python -m project3_kick_control.rl.train_ppo \
  --config project3_kick_control/configs/residual_kick.yaml \
  --output-dir outputs/rl

echo "=== [5/6] Residual policy evaluation ==="
python -m project3_kick_control.rl.evaluate_policy \
  --config project3_kick_control/configs/residual_kick.yaml \
  --policy outputs/rl/residual_kick_policy.zip \
  --episodes 30 \
  --output outputs/rl/evaluation_report_residual.json

echo "=== [6/6] Comparison report ==="
python -m project3_kick_control.rl.compare_reports \
  --baseline outputs/rl/evaluation_report_baseline.json \
  --residual outputs/rl/evaluation_report_residual.json \
  --output docs/rl_comparison_report.md

echo "=== DONE ==="

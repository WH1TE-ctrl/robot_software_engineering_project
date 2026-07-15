#!/usr/bin/env bash
# Train residual PPO policy (phase 16). Requires requirements-rl.txt.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

CONFIG="${RL_CONFIG:-project3_kick_control/configs/residual_kick.yaml}"
OUTPUT_DIR="${RL_OUTPUT_DIR:-outputs/rl}"

python -m project3_kick_control.rl.train_ppo \
  --config "$CONFIG" \
  --output-dir "$OUTPUT_DIR" \
  "$@"

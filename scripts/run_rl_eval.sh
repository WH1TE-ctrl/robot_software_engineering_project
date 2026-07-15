#!/usr/bin/env bash
# Evaluate rule-only baseline or trained residual policy.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if [ -d ".venv" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

POLICY="${1:-}"
CONFIG="${RL_CONFIG:-project3_kick_control/configs/residual_kick.yaml}"
OUTPUT="${RL_EVAL_OUTPUT:-outputs/rl/evaluation_report.json}"
if [ -n "$POLICY" ]; then
python -m project3_kick_control.rl.evaluate_policy \
  --config "$CONFIG" \
  --policy "$POLICY" \
  --episodes 30 \
  --output "$OUTPUT"
else
  python -m project3_kick_control.rl.evaluate_policy \
    --config "$CONFIG" \
    --episodes 30 \
    --output "$OUTPUT"
fi

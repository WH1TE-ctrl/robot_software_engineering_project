#!/usr/bin/env bash
# Create goal-tuning variant configs from residual_kick_hard.yaml
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BASE="$ROOT/project3_kick_control/configs/residual_kick_hard.yaml"
CFG="$ROOT/project3_kick_control/configs"

cp "$BASE" "$CFG/residual_kick_hard_s088.yaml"
sed -i 's/name: residual_flat_kick_hard/name: residual_flat_kick_hard_s088/' "$CFG/residual_kick_hard_s088.yaml"
sed -i 's/strength: 0.75/strength: 0.88/' "$CFG/residual_kick_hard_s088.yaml"

cp "$BASE" "$CFG/residual_kick_hard_s090.yaml"
sed -i 's/name: residual_flat_kick_hard/name: residual_flat_kick_hard_s090/' "$CFG/residual_kick_hard_s090.yaml"
sed -i 's/strength: 0.75/strength: 0.90/' "$CFG/residual_kick_hard_s090.yaml"

cp "$BASE" "$CFG/residual_kick_hard_s092_swing.yaml"
sed -i 's/name: residual_flat_kick_hard/name: residual_flat_kick_hard_s092_swing/' "$CFG/residual_kick_hard_s092_swing.yaml"
sed -i 's/strength: 0.75/strength: 0.92/' "$CFG/residual_kick_hard_s092_swing.yaml"
sed -i 's/forward_swing: 0.2/forward_swing: 0.16/' "$CFG/residual_kick_hard_s092_swing.yaml"
sed -i 's/contact: 0.1/contact: 0.08/' "$CFG/residual_kick_hard_s092_swing.yaml"

python3 <<'PY'
from pathlib import Path
import yaml

path = Path("project3_kick_control/configs/residual_kick_hard_s092_swing.yaml")
cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
cfg["keyframes"]["FORWARD_SWING"].update({
    "duration": 0.16,
    "joint_positions": {
        "joint_00": -0.08, "joint_01": 0.10, "joint_02": 0.55,
        "joint_03": -0.05, "joint_04": -0.15, "joint_05": 0.0,
    },
    "joint_velocities": {
        "joint_00": 0.0, "joint_01": 0.0, "joint_02": 1.6,
        "joint_03": 1.0, "joint_04": 0.6, "joint_05": 0.0,
    },
    "kp_scale": 1.3,
})
cfg["keyframes"]["CONTACT"].update({
    "duration": 0.08,
    "joint_positions": {
        "joint_00": -0.08, "joint_01": 0.10, "joint_02": 0.58,
        "joint_03": -0.04, "joint_04": -0.12, "joint_05": 0.0,
    },
    "joint_velocities": {
        "joint_00": 0.0, "joint_01": 0.0, "joint_02": 1.2,
        "joint_03": 0.6, "joint_04": 0.3, "joint_05": 0.0,
    },
})
path.write_text(yaml.dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
print("Updated", path)
PY

echo "Variant configs ready in $CFG"

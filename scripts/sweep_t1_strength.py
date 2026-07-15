"""Sweep T1 kick strength to find RECOVER instability."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from common.config_loader import load_config
from project3_kick_control.adapters.mujoco_adapter import MuJoCoAdapter

base = (PROJECT_ROOT / "project3_kick_control/configs/t1_kick.yaml").read_text(encoding="utf-8")
for strength in (0.75, 0.80, 0.85, 0.90, 0.95):
    text = base.replace("strength: 0.75", f"strength: {strength}", 1)
    cfg_path = PROJECT_ROOT / f"outputs/t1_stability/t1_kick_s{int(strength * 100):03d}.yaml"
    cfg_path.write_text(text, encoding="utf-8")
    log = MuJoCoAdapter(config=load_config(cfg_path), config_path=cfg_path).run_kick(seed=42, video_path=None)
    print(
        f"strength={strength:.2f} fell={log.robot_fell} stage={log.failure_stage!r} "
        f"dist={log.ball_distance:.2f} dir={log.direction_error_deg:.1f} "
        f"stab={log.success['stability_success']}"
    )

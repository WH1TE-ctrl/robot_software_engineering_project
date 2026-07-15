"""Find T1 instability under batch perturbations."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from common.config_loader import load_config
from project3_kick_control.adapters.mujoco_adapter import MuJoCoAdapter

cfg_path = PROJECT_ROOT / "project3_kick_control/configs/t1_kick.yaml"
for seed in range(42, 52):
    log = MuJoCoAdapter(config=load_config(cfg_path), config_path=cfg_path).run_kick(seed=seed, video_path=None)
    if log.robot_fell or not log.success["stability_success"]:
        print(f"seed={seed} fell={log.robot_fell} stage={log.failure_stage} dist={log.ball_distance:.2f}")

print("done baseline seeds 42-51")

for noise in (1.0, 2.0, 3.0):
    cfg = load_config(cfg_path)
    cfg = copy.deepcopy(cfg)
    cfg.setdefault("batch", {})["torso_orientation_noise_deg"] = noise
    tmp = PROJECT_ROOT / f"outputs/t1_stability/noise_{noise}.yaml"
    import yaml
    tmp.write_text(yaml.dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    log = MuJoCoAdapter(config=cfg, config_path=tmp).run_kick(seed=42, video_path=None)
    print(f"noise={noise} fell={log.robot_fell} dist={log.ball_distance:.2f} stab={log.success['stability_success']}")

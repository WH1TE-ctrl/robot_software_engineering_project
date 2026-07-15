#!/usr/bin/env python3
"""Compare T1 MuJoCo stability tuning variants."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from common.config_loader import load_config
from project3_kick_control.adapters.mujoco_adapter import MuJoCoAdapter


def run_variant(config_path: str, video_path: str, seed: int = 42) -> dict:
    config = load_config(config_path)
    adapter = MuJoCoAdapter(config=config, config_path=config_path)
    log = adapter.run_kick(seed=seed, video_path=video_path)
    return {
        "variant": Path(config_path).stem,
        "config_path": config_path,
        "effective_contact": bool(log.effective_contact),
        "ball_distance": float(log.ball_distance),
        "maximum_ball_speed": float(log.maximum_ball_speed),
        "direction_error_deg": float(log.direction_error_deg),
        "robot_fell": bool(log.robot_fell),
        "failure_stage": log.failure_stage,
        "failure_reason": log.failure_reason,
        "stability_success": bool(log.success["stability_success"]),
        "overall_success": bool(log.success["overall_success"]),
        "contact_success": bool(log.success["contact_success"]),
        "direction_success": bool(log.success["direction_success"]),
        "goal_success": bool(log.success["goal_success"]),
        "recovery_time": log.recovery_time,
        "video_path": video_path,
        "final_ball_x": float(log.final_ball_position[0]),
        "torso_final_z": float(log.final_ball_position[2]) if False else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", default="outputs/t1_stability_comparison.json")
    parser.add_argument(
        "--variants",
        nargs="+",
        default=[
            "project3_kick_control/configs/t1_kick.yaml",
            "project3_kick_control/configs/t1_kick_lower_strength.yaml",
            "project3_kick_control/configs/t1_kick_slower_recover.yaml",
            "project3_kick_control/configs/t1_kick_stronger_balance.yaml",
            "project3_kick_control/configs/t1_kick_stable.yaml",
        ],
    )
    args = parser.parse_args()

    rows = []
    for config_path in args.variants:
        stem = Path(config_path).stem
        video = f"outputs/videos/{stem}.mp4"
        Path(video).parent.mkdir(parents=True, exist_ok=True)
        print(f"[t1] Running {stem} ...", flush=True)
        row = run_variant(config_path, video, seed=args.seed)
        rows.append(row)
        print(
            f"  fell={row['robot_fell']} stability={row['stability_success']} "
            f"dist={row['ball_distance']:.2f}m err={row['direction_error_deg']:.1f}°",
            flush=True,
        )

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[t1] Wrote {output}")
    _print_table(rows)
    return 0


def _print_table(rows: list[dict]) -> None:
    headers = [
        "variant",
        "effective_contact",
        "ball_distance",
        "maximum_ball_speed",
        "direction_error_deg",
        "robot_fell",
        "failure_stage",
        "failure_reason",
        "stability_success",
        "overall_success",
        "video_path",
    ]
    print("\n| " + " | ".join(headers) + " |")
    print("|" + "|".join(["---"] * len(headers)) + "|")
    for row in rows:
        print("| " + " | ".join(str(row[h]) for h in headers) + " |")


if __name__ == "__main__":
    raise SystemExit(main())

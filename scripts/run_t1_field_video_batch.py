#!/usr/bin/env python3
"""Generate multiple T1 field kick MP4s (6-8s each, full ball trajectory)."""

from __future__ import annotations

import argparse
import copy
import json
import random
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from common.config_loader import load_config
from project3_kick_control.adapters.mujoco_adapter import MuJoCoAdapter
from project3_kick_control.evaluation.batch_runner import apply_trial_perturbation

DEFAULT_CONFIG = "project3_kick_control/configs/t1_kick_field.yaml"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Batch-render T1 field kick videos.")
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="YAML config path.")
    parser.add_argument("--count", type=int, default=10, help="Number of videos.")
    parser.add_argument("--seed-start", type=int, default=42, help="First random seed.")
    parser.add_argument("--min-sec", type=float, default=6.0, help="Minimum video duration (sim seconds).")
    parser.add_argument("--max-sec", type=float, default=8.0, help="Maximum video duration (sim seconds).")
    parser.add_argument(
        "--output-dir",
        default="outputs/videos/field_batch",
        help="Directory for MP4 files.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = PROJECT_ROOT / config_path

    base_config = load_config(config_path)
    output_dir = Path(args.output_dir)
    if not output_dir.is_absolute():
        output_dir = PROJECT_ROOT / output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    adapter = MuJoCoAdapter(base_config, config_path)
    min_sec = max(float(args.min_sec), 0.1)
    max_sec = max(float(args.max_sec), min_sec)

    print(f"[field_video_batch] Rendering {args.count} videos -> {output_dir}")
    print(f"[field_video_batch] Duration target: {min_sec:.1f}-{max_sec:.1f}s sim time each")

    reports: list[dict] = []

    for index in range(args.count):
        seed = int(args.seed_start) + index
        rng = random.Random(seed)
        target_duration = rng.uniform(min_sec, max_sec)

        trial_config = apply_trial_perturbation(copy.deepcopy(base_config), seed)
        trial_config["simulation"]["video_followthrough"] = True
        trial_config["simulation"]["video_target_duration_sec"] = target_duration
        trial_config["simulation"]["max_duration"] = max(10.0, max_sec + 1.5)
        trial_config["simulation"]["record_video"] = True

        video_name = f"t1_kick_field_{index + 1:02d}.mp4"
        video_path = output_dir / video_name
        exp_id = f"field-{index + 1:02d}"

        log = adapter.run_kick(
            seed=seed,
            experiment_id=exp_id,
            config=trial_config,
            video_path=video_path,
        )

        frames = adapter.last_video_result.frame_count if adapter.last_video_result else 0
        fps = float(trial_config["simulation"].get("video_fps", 30.0))
        approx_video_sec = frames / fps if fps > 0 else 0.0
        direction = trial_config["kick"]["direction_deg"]
        role = str(trial_config.get("robot", {}).get("spawn_preset_label", ""))
        goal_success = bool(log.success.get("goal_success", False))
        overall_success = bool(log.success.get("overall_success", False))
        summary = {
            "experiment_id": exp_id,
            "seed": seed,
            "role": role,
            "video": str(video_path),
            "direction_deg": float(direction),
            "spawn_position": list(trial_config.get("robot", {}).get("spawn_position", [])),
            "ball_initial_position": list(trial_config["ball"]["initial_position"]),
            "goal_success": goal_success,
            "overall_success": overall_success,
            "robot_fell": log.robot_fell,
            "ball_peak_height": log.ball_peak_height,
            "maximum_ball_speed": log.maximum_ball_speed,
            "final_ball_position": list(log.final_ball_position),
        }
        reports.append(summary)
        role_text = f"{role} " if role else ""
        print(
            f"  [{index + 1:02d}/{args.count}] seed={seed} "
            f"{role_text}aim={direction:+.2f}° goal={'IN' if goal_success else 'OUT'} "
            f"sim={log.end_time:.2f}s "
            f"video≈{approx_video_sec:.1f}s frames={frames} -> {video_path.name}"
        )

    goal_count = sum(1 for item in reports if item["goal_success"])
    goal_rate = goal_count / len(reports) if reports else 0.0
    batch_summary = {
        "config": str(config_path),
        "trials": len(reports),
        "goal_count": goal_count,
        "goal_rate": goal_rate,
        "overall_success_count": sum(1 for item in reports if item["overall_success"]),
        "fall_count": sum(1 for item in reports if item["robot_fell"]),
        "reports": reports,
    }
    report_path = output_dir / "field_batch_summary.json"
    report_path.write_text(json.dumps(batch_summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print(
        f"[field_video_batch] Goal rate: {goal_count}/{len(reports)} "
        f"({goal_rate * 100:.1f}%)"
    )
    print(f"[field_video_batch] Summary -> {report_path}")
    print("[field_video_batch] Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

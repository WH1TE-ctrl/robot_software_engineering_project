#!/usr/bin/env python3
"""生成多段 T1 球场高踢（chip）演示视频。"""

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
from project3_kick_control.evaluation.metrics import ball_goal_crossing_height

DEFAULT_CONFIG = "project3_kick_control/configs/t1_chip_kick.yaml"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Batch-render T1 chip-kick videos.")
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="YAML config path.")
    parser.add_argument("--count", type=int, default=3, help="Number of videos.")
    parser.add_argument("--seed-start", type=int, default=42, help="First random seed.")
    parser.add_argument("--min-sec", type=float, default=5.0, help="Minimum video duration (sim seconds).")
    parser.add_argument("--max-sec", type=float, default=7.0, help="Maximum video duration (sim seconds).")
    parser.add_argument(
        "--output-dir",
        default="outputs/videos/chip_batch",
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
    reports: list[dict] = []

    print(f"[chip_video_batch] Rendering {args.count} videos -> {output_dir}")

    for index in range(args.count):
        seed = int(args.seed_start) + index
        rng = random.Random(seed)
        target_duration = rng.uniform(min_sec, max_sec)

        trial_config = apply_trial_perturbation(copy.deepcopy(base_config), seed)
        trial_config["simulation"]["video_followthrough"] = True
        trial_config["simulation"]["video_target_duration_sec"] = target_duration
        trial_config["simulation"]["max_duration"] = max(10.0, max_sec + 1.5)
        trial_config["simulation"]["record_video"] = True

        video_name = f"t1_chip_kick_{index + 1:02d}.mp4"
        video_path = output_dir / video_name
        exp_id = f"chip-{index + 1:02d}"

        log = adapter.run_kick(
            seed=seed,
            experiment_id=exp_id,
            config=trial_config,
            video_path=video_path,
        )

        frames = adapter.last_video_result.frame_count if adapter.last_video_result else 0
        fps = float(trial_config["simulation"].get("video_fps", 30.0))
        approx_video_sec = frames / fps if fps > 0 else 0.0
        cross_z = ball_goal_crossing_height(adapter.last_history)
        summary = {
            "experiment_id": exp_id,
            "seed": seed,
            "video": str(video_path),
            "maximum_ball_z_speed": log.maximum_ball_z_speed,
            "ball_peak_height": log.ball_peak_height,
            "goal_crossing_height": cross_z,
            "maximum_ball_speed": log.maximum_ball_speed,
            "robot_fell": log.robot_fell,
            "chip_success": log.success.get("chip_success", False),
            "overall_success": log.success.get("overall_success", False),
        }
        reports.append(summary)
        cross_label = f"{cross_z:.2f}" if cross_z is not None else "n/a"
        print(
            f"  [{index + 1:02d}/{args.count}] seed={seed} "
            f"vz={log.maximum_ball_z_speed:.2f} peak_z={log.ball_peak_height:.2f} "
            f"cross_z={cross_label} "
            f"chip={summary['chip_success']} fell={log.robot_fell} "
            f"video≈{approx_video_sec:.1f}s -> {video_path.name}"
        )

    report_path = output_dir / "chip_batch_summary.json"
    report_path.write_text(json.dumps(reports, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[chip_video_batch] Summary -> {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Command-line interface for the kick-control project."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from common.config_loader import load_config
from project3_kick_control.adapters.mock_adapter import MockAdapter
from project3_kick_control.adapters.mujoco_adapter import MuJoCoAdapter


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""

    parser = argparse.ArgumentParser(description="Run a Booster T1 flat-kick demo.")
    parser.add_argument("--env", choices=["mock", "mujoco"], default=None, help="Environment type.")
    parser.add_argument(
        "--config",
        default="project3_kick_control/configs/default_kick.yaml",
        help="Path to the YAML configuration file.",
    )
    parser.add_argument("--seed", type=int, default=None, help="Optional random seed override.")
    parser.add_argument(
        "--output",
        default="outputs/reports/latest_mock_evaluation.json",
        help="Path for the latest EvaluationLog JSON output.",
    )
    parser.add_argument(
        "--video-output",
        default=None,
        help="Optional MP4 output path. Defaults to outputs/videos/<experiment_id>.mp4 when record_video=true.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run one configured demo and write an EvaluationLog JSON file."""

    args = build_parser().parse_args(argv)
    config_path = Path(args.config)
    config = load_config(config_path)
    env_name = args.env or config["simulation"]["environment"]

    if env_name == "mock":
        adapter = MockAdapter(config=config, config_path=config_path)
    elif env_name == "mujoco":
        adapter = MuJoCoAdapter(config=config, config_path=config_path)
    else:
        raise SystemExit(f"Unsupported environment: {env_name}")

    log = adapter.run_kick(seed=args.seed, video_path=args.video_output)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(log.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps(log.to_dict(), indent=2, ensure_ascii=False))
    print(f"[mock-demo] Wrote EvaluationLog to {output_path}")
    if adapter.last_video_result is not None:
        if adapter.last_video_result.error:
            print(f"[mock-demo] Video recording failed: {adapter.last_video_result.error}")
        elif adapter.last_video_result.frame_count > 0:
            print(
                f"[mock-demo] Wrote video ({adapter.last_video_result.frame_count} frames) "
                f"to {adapter.last_video_result.path}"
            )
    return 0

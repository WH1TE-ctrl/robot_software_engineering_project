"""Run repeated kick trials and generate CSV, JSON, Markdown, and figures."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from project3_kick_control.evaluation.batch_runner import BatchRunner


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run batch kick evaluation trials.")
    parser.add_argument("--env", choices=["mock", "mujoco"], default="mock")
    parser.add_argument(
        "--config",
        default="project3_kick_control/configs/default_kick.yaml",
        help="Path to YAML configuration file.",
    )
    parser.add_argument("--trials", type=int, default=30, help="Number of trials to run.")
    parser.add_argument(
        "--output-dir",
        default="outputs",
        help="Directory for CSV, reports, and figures.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    runner = BatchRunner(
        config_path=args.config,
        environment=args.env,
        output_dir=args.output_dir,
    )
    result = runner.run(trials=args.trials)
    print(f"[batch] Completed {len(result.logs)} trials")
    print(f"[batch] CSV: {result.csv_path}")
    for name, path in result.report_paths.items():
        print(f"[batch] {name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

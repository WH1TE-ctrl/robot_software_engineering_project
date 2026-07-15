#!/usr/bin/env python3
"""Compare goal_success tuning variants under hard Mock config."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from common.config_loader import load_config
from project3_kick_control.evaluation.batch_runner import BatchRunner


def summarize(logs, variant: str, config_path: str) -> dict:
    config = load_config(config_path)
    goal_x = float(config["goal"]["center"][0])
    goal_y = float(config["goal"]["center"][1])
    half_width = float(config["goal"]["width"]) / 2.0
    goal_height = float(config["goal"]["height"])
    count = max(len(logs), 1)

    def rate(key: str) -> float:
        return sum(1 for log in logs if log.success.get(key)) / count

    def mean_attr(attr: str) -> float:
        values = [float(getattr(log, attr)) for log in logs if getattr(log, attr) is not None]
        return sum(values) / max(len(values), 1)

    failures = Counter()
    for log in logs:
        if log.success.get("goal_success"):
            continue
        if not log.success.get("contact_success"):
            failures["no_contact"] += 1
        elif not log.success.get("direction_success"):
            failures["direction_miss"] += 1
        elif log.final_ball_position[0] < goal_x:
            failures["short_of_goal_line"] += 1
        elif not (goal_y - half_width <= log.final_ball_position[1] <= goal_y + half_width):
            failures["wide_of_goal"] += 1
        elif log.final_ball_position[2] > goal_height:
            failures["over_crossbar"] += 1
        else:
            failures["other"] += 1

    return {
        "variant": variant,
        "goal_success": rate("goal_success"),
        "overall_success": rate("overall_success"),
        "contact_success": rate("contact_success"),
        "direction_success": rate("direction_success"),
        "stability_success": rate("stability_success"),
        "mean_ball_distance": mean_attr("ball_distance"),
        "mean_max_ball_speed": mean_attr("maximum_ball_speed"),
        "mean_direction_error": mean_attr("direction_error_deg"),
        "mean_final_ball_x": _mean_final_x(logs),
        "failure_breakdown": dict(failures),
    }


def _mean_final_x(logs) -> float:
    values = [float(log.final_ball_position[0]) for log in logs]
    return sum(values) / max(len(values), 1)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trials", type=int, default=30)
    parser.add_argument(
        "--variants",
        nargs="+",
        default=[
            "project3_kick_control/configs/residual_kick_hard.yaml",
            "project3_kick_control/configs/residual_kick_hard_s088.yaml",
            "project3_kick_control/configs/residual_kick_hard_s090.yaml",
            "project3_kick_control/configs/residual_kick_hard_s092_swing.yaml",
        ],
    )
    parser.add_argument("--output", default="outputs/goal_tuning_comparison.json")
    args = parser.parse_args()

    rows = []
    for config_path in args.variants:
        variant = Path(config_path).stem
        runner = BatchRunner(config_path=config_path, environment="mock", output_dir=f"outputs/goal_tuning/{variant}")
        result = runner.run(trials=args.trials)
        rows.append(summarize(result.logs, variant, config_path))
        print(f"[tuning] {variant}: goal_success={rows[-1]['goal_success']:.1%}")

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[tuning] Wrote {output}")
    _print_table(rows)
    return 0


def _print_table(rows: list[dict]) -> None:
    headers = [
        "variant",
        "goal_success",
        "overall_success",
        "contact_success",
        "direction_success",
        "stability_success",
        "mean_ball_distance",
        "mean_max_ball_speed",
        "mean_direction_error",
        "mean_final_ball_x",
        "failure_breakdown",
    ]
    print("\n| " + " | ".join(headers) + " |")
    print("|" + "|".join(["---"] * len(headers)) + "|")
    for row in rows:
        cells = []
        for key in headers:
            val = row[key]
            if key.endswith("_success"):
                cells.append(f"{100 * float(val):.1f}%")
            elif key == "variant":
                cells.append(str(val))
            elif key == "failure_breakdown":
                cells.append(str(val))
            elif isinstance(val, float):
                cells.append(f"{val:.3f}")
            else:
                cells.append(str(val))
        print("| " + " | ".join(cells) + " |")


if __name__ == "__main__":
    raise SystemExit(main())

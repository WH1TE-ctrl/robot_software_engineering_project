#!/usr/bin/env python3
"""Run multi-seed T1 MuJoCo batch validation for t1_kick_stable.yaml."""

from __future__ import annotations

import argparse
import copy
import json
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from common.config_loader import load_config
from project3_kick_control.adapters.mujoco_adapter import MuJoCoAdapter
from project3_kick_control.evaluation.batch_runner import apply_trial_perturbation
from project3_kick_control.evaluation.csv_writer import log_to_row, write_trials_csv


def summarize(logs, *, config_path: str, reference_ball_distance: float | None = None) -> dict:
    total = max(len(logs), 1)

    def rate(key: str) -> float:
        return sum(1 for log in logs if log.success.get(key)) / total

    def mean_attr(attr: str) -> float:
        values = [float(getattr(log, attr)) for log in logs if getattr(log, attr) is not None]
        return sum(values) / max(len(values), 1)

    failures = Counter()
    for log in logs:
        if log.success.get("overall_success"):
            continue
        reason = log.failure_reason or "unknown"
        if log.robot_fell:
            failures["robot_fell"] += 1
        elif not log.success.get("contact_success"):
            failures["no_contact"] += 1
        elif not log.success.get("direction_success"):
            failures["direction_miss"] += 1
        elif not log.success.get("stability_success"):
            failures["stability_fail"] += 1
        elif not log.success.get("goal_success"):
            failures["goal_miss"] += 1
        else:
            failures[reason or "other"] += 1

    mean_dist = mean_attr("ball_distance")
    summary = {
        "config_path": config_path,
        "total_trials": len(logs),
        "contact_success_rate": rate("contact_success"),
        "direction_success_rate": rate("direction_success"),
        "goal_success_rate": rate("goal_success"),
        "stability_success_rate": rate("stability_success"),
        "overall_success_rate": rate("overall_success"),
        "robot_fell_count": sum(1 for log in logs if log.robot_fell),
        "mean_ball_distance": mean_dist,
        "mean_maximum_ball_speed": mean_attr("maximum_ball_speed"),
        "mean_direction_error_deg": mean_attr("direction_error_deg"),
        "failure_breakdown": dict(failures),
    }
    if reference_ball_distance is not None and reference_ball_distance > 0:
        summary["ball_distance_vs_reference"] = mean_dist / reference_ball_distance
    return summary


def run_batch(config_path: str, trials: int, seed_start: int | None = None) -> tuple[list, dict]:
    base = load_config(config_path)
    start = int(seed_start if seed_start is not None else base.get("batch", {}).get("seed_start", 42))
    logs = []
    rows = []
    adapter_path = config_path

    for index in range(trials):
        seed = start + index
        trial_config = apply_trial_perturbation(base, seed)
        trial_config = copy.deepcopy(trial_config)
        trial_config.setdefault("simulation", {})["record_video"] = False
        trial_config.setdefault("simulation", {})["render"] = False
        exp_id = f"t1-stable-{index + 1:04d}"
        adapter = MuJoCoAdapter(trial_config, adapter_path)
        log = adapter.run_kick(seed=seed, experiment_id=exp_id, config=trial_config, video_path=None)
        logs.append(log)
        rows.append(
            log_to_row(
                log,
                environment="mujoco",
                trial_context={
                    "kick_leg": trial_config["kick"]["leg"],
                    "direction_deg": trial_config["kick"]["direction_deg"],
                    "strength": trial_config["kick"]["strength"],
                },
            )
        )
        print(
            f"[batch] seed={seed} fell={log.robot_fell} stab={log.success['stability_success']} "
            f"goal={log.success['goal_success']} dist={log.ball_distance:.2f}",
            flush=True,
        )

    return logs, {"rows": rows, "seed_start": start}


def check_criteria(summary: dict, reference_ball_distance: float) -> dict[str, bool]:
    return {
        "stability_success_rate >= 90%": summary["stability_success_rate"] >= 0.90,
        "robot_fell_count <= 3": summary["robot_fell_count"] <= 3,
        "contact_success_rate >= 90%": summary["contact_success_rate"] >= 0.90,
        "direction_success_rate >= 80%": summary["direction_success_rate"] >= 0.80,
        "mean_ball_distance >= 80% reference": summary["mean_ball_distance"] >= 0.80 * reference_ball_distance,
    }


def render_markdown(summary: dict, *, criteria: dict[str, bool], demo_passed: bool | None = None) -> str:
    lines = [
        "# T1 MuJoCo Stable 配置 Batch 验证报告",
        "",
        f"**配置**：`{summary['config_path']}`",
        "",
        "## 汇总指标",
        "",
        "| 指标 | 值 |",
        "|---|---:|",
        f"| total_trials | {summary['total_trials']} |",
        f"| contact_success_rate | {100 * summary['contact_success_rate']:.1f}% |",
        f"| direction_success_rate | {100 * summary['direction_success_rate']:.1f}% |",
        f"| goal_success_rate | {100 * summary['goal_success_rate']:.1f}% |",
        f"| stability_success_rate | {100 * summary['stability_success_rate']:.1f}% |",
        f"| overall_success_rate | {100 * summary['overall_success_rate']:.1f}% |",
        f"| robot_fell_count | {summary['robot_fell_count']} |",
        f"| mean_ball_distance | {summary['mean_ball_distance']:.3f} m |",
        f"| mean_maximum_ball_speed | {summary['mean_maximum_ball_speed']:.3f} m/s |",
        f"| mean_direction_error_deg | {summary['mean_direction_error_deg']:.2f}° |",
        "",
        "## failure_breakdown",
        "",
    ]
    if summary["failure_breakdown"]:
        for reason, count in summary["failure_breakdown"].items():
            lines.append(f"- {reason}: {count}")
    else:
        lines.append("- （无失败）")
    lines.extend(["", "## 成功标准检查", ""])
    for name, passed in criteria.items():
        lines.append(f"- [{'x' if passed else ' '}] {name}")
    all_pass = all(criteria.values())
    lines.extend(
        [
            "",
            "## 结论",
            "",
            f"- 单次 stable demo：{'通过' if demo_passed else '未验证/未通过'}",
            f"- 30 trial batch：{'**通过**' if all_pass else '**未完全通过**'}",
            f"- robot_fell：{summary['robot_fell_count']} / {summary['total_trials']}",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="T1 stable MuJoCo batch validation.")
    parser.add_argument(
        "--config",
        default="project3_kick_control/configs/t1_kick_stable.yaml",
    )
    parser.add_argument("--trials", type=int, default=30)
    parser.add_argument("--reference-ball-distance", type=float, default=3.9034345718601)
    parser.add_argument("--csv", default="outputs/t1_stable_batch.csv")
    parser.add_argument("--summary", default="outputs/t1_stable_batch_summary.json")
    parser.add_argument("--report", default="docs/t1_stable_batch_report.md")
    args = parser.parse_args()

    logs, _meta = run_batch(args.config, args.trials)
    summary = summarize(logs, config_path=args.config, reference_ball_distance=args.reference_ball_distance)
    criteria = check_criteria(summary, args.reference_ball_distance)
    summary["success_criteria"] = criteria
    summary["batch_passed"] = all(criteria.values())

    csv_path = Path(args.csv)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    write_trials_csv(csv_path, _meta["rows"])

    summary_path = Path(args.summary)
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    report_path = Path(args.report)
    report_path.write_text(render_markdown(summary, criteria=criteria), encoding="utf-8")

    print(f"[batch] Wrote {csv_path}")
    print(f"[batch] Wrote {summary_path}")
    print(f"[batch] Wrote {report_path}")
    print(f"[batch] batch_passed={summary['batch_passed']}")
    return 0 if summary["batch_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

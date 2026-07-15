"""JSON, Markdown, and figure generation for batch evaluation."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from statistics import mean, pstdev
from typing import Any

import matplotlib.pyplot as plt

from common.interfaces import EvaluationLog


class ReportGenerator:
    """Generate summary reports and figures from batch EvaluationLogs."""

    def __init__(self, output_dir: str | Path) -> None:
        self.output_dir = Path(output_dir)
        self.reports_dir = self.output_dir / "reports"
        self.figures_dir = self.output_dir / "figures"
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.figures_dir.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        logs: list[EvaluationLog],
        *,
        environment: str,
        config_path: str,
        csv_path: str,
    ) -> dict[str, str]:
        """Write summary JSON, Markdown, and figure files."""

        summary = self._build_summary(logs, environment=environment, config_path=config_path, csv_path=csv_path)
        json_path = self.reports_dir / "summary.json"
        md_path = self.reports_dir / "summary.md"
        json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        md_path.write_text(self._summary_markdown(summary), encoding="utf-8")
        figure_paths = self._write_figures(logs)
        summary["output_files"] = {
            "csv": csv_path,
            "summary_json": str(json_path),
            "summary_md": str(md_path),
            **figure_paths,
        }
        json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        return {
            "summary_json": str(json_path),
            "summary_md": str(md_path),
            **figure_paths,
        }

    def _build_summary(
        self,
        logs: list[EvaluationLog],
        *,
        environment: str,
        config_path: str,
        csv_path: str,
    ) -> dict[str, Any]:
        total = len(logs)
        success_counts = {
            "contact_success": sum(1 for log in logs if log.success["contact_success"]),
            "direction_success": sum(1 for log in logs if log.success["direction_success"]),
            "goal_success": sum(1 for log in logs if log.success["goal_success"]),
            "stability_success": sum(1 for log in logs if log.success["stability_success"]),
            "overall_success": sum(1 for log in logs if log.success["overall_success"]),
        }
        rates = {key: (value / total if total else 0.0) for key, value in success_counts.items()}
        failure_counter = Counter(
            (log.failure_reason or "none") for log in logs if not log.success["overall_success"]
        )
        direction_errors = [log.direction_error_deg for log in logs]
        ball_speeds = [log.maximum_ball_speed for log in logs]
        ball_distances = [log.ball_distance for log in logs]
        recovery_times = [log.recovery_time for log in logs if log.recovery_time is not None]

        return {
            "environment": environment,
            "config_path": config_path,
            "total_trials": total,
            "success_counts": success_counts,
            "success_rates": rates,
            "metrics": {
                "direction_error_deg": self._stats(direction_errors),
                "maximum_ball_speed": self._stats(ball_speeds),
                "ball_distance": self._stats(ball_distances),
                "recovery_time": self._stats(recovery_times),
            },
            "failure_breakdown": dict(failure_counter),
            "exception_trials": [
                {
                    "experiment_id": log.experiment_id,
                    "exception_type": log.exception_type,
                    "exception_message": log.exception_message,
                }
                for log in logs
                if log.exception_type
            ],
            "csv_path": csv_path,
        }

    def _stats(self, values: list[float]) -> dict[str, float | int]:
        if not values:
            return {"count": 0, "mean": 0.0, "std": 0.0, "min": 0.0, "max": 0.0}
        return {
            "count": len(values),
            "mean": mean(values),
            "std": pstdev(values) if len(values) > 1 else 0.0,
            "min": min(values),
            "max": max(values),
        }

    def _summary_markdown(self, summary: dict[str, Any]) -> str:
        lines = [
            "# Batch Kick Evaluation Summary",
            "",
            f"- Environment: `{summary['environment']}`",
            f"- Config: `{summary['config_path']}`",
            f"- Total trials: {summary['total_trials']}",
            "",
            "## Success Rates",
            "",
        ]
        for key, rate in summary["success_rates"].items():
            count = summary["success_counts"][key]
            lines.append(f"- {key}: {count}/{summary['total_trials']} ({rate * 100:.1f}%)")
        lines.extend(["", "## Metrics", ""])
        for metric_name, stats in summary["metrics"].items():
            lines.append(
                f"- {metric_name}: mean={stats['mean']:.3f}, std={stats['std']:.3f}, "
                f"min={stats['min']:.3f}, max={stats['max']:.3f}"
            )
        lines.extend(["", "## Failure Breakdown", ""])
        if summary["failure_breakdown"]:
            for reason, count in summary["failure_breakdown"].items():
                lines.append(f"- {reason}: {count}")
        else:
            lines.append("- none")
        if summary["exception_trials"]:
            lines.extend(["", "## Exceptions", ""])
            for item in summary["exception_trials"]:
                lines.append(
                    f"- {item['experiment_id']}: {item['exception_type']} - {item['exception_message']}"
                )
        return "\n".join(lines) + "\n"

    def _write_figures(self, logs: list[EvaluationLog]) -> dict[str, str]:
        paths: dict[str, str] = {}
        total = len(logs) or 1
        success_rates = {
            "contact_success_rate.png": sum(1 for log in logs if log.success["contact_success"]) / total,
            "direction_success_rate.png": sum(1 for log in logs if log.success["direction_success"]) / total,
            "goal_success_rate.png": sum(1 for log in logs if log.success["goal_success"]) / total,
        }
        for filename, rate in success_rates.items():
            path = self.figures_dir / filename
            plt.figure(figsize=(4, 4))
            plt.bar(["success", "failure"], [rate, 1.0 - rate], color=["#2ca02c", "#d62728"])
            plt.ylim(0.0, 1.0)
            plt.title(filename.replace("_", " ").replace(".png", ""))
            plt.tight_layout()
            plt.savefig(path)
            plt.close()
            paths[filename.replace(".png", "")] = str(path)

        metric_specs = [
            ("direction_error.png", [log.direction_error_deg for log in logs], "Direction Error (deg)"),
            ("ball_speed.png", [log.maximum_ball_speed for log in logs], "Maximum Ball Speed (m/s)"),
            ("ball_distance.png", [log.ball_distance for log in logs], "Ball Distance (m)"),
            (
                "recovery_time.png",
                [log.recovery_time for log in logs if log.recovery_time is not None],
                "Recovery Time (s)",
            ),
        ]
        for filename, values, label in metric_specs:
            path = self.figures_dir / filename
            plt.figure(figsize=(6, 4))
            if values:
                plt.plot(range(1, len(values) + 1), values, marker="o")
            else:
                plt.text(0.5, 0.5, "No data", ha="center", va="center")
            plt.xlabel("Trial Index")
            plt.ylabel(label)
            plt.title(filename.replace("_", " ").replace(".png", ""))
            plt.tight_layout()
            plt.savefig(path)
            plt.close()
            paths[filename.replace(".png", "")] = str(path)
        return paths

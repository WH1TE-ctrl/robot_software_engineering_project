"""CSV writer for batch kick-evaluation logs."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from common.interfaces import EvaluationLog

CSV_COLUMNS = [
    "experiment_id",
    "seed",
    "environment",
    "config_path",
    "kick_leg",
    "direction_deg",
    "strength",
    "ball_initial_x",
    "ball_initial_y",
    "ball_initial_z",
    "ball_final_x",
    "ball_final_y",
    "ball_final_z",
    "ball_distance",
    "maximum_ball_speed",
    "maximum_ball_z_speed",
    "ball_peak_height",
    "direction_error_deg",
    "effective_contact",
    "contact_success",
    "direction_success",
    "goal_success",
    "stability_success",
    "chip_success",
    "robot_fell",
    "recovery_time",
    "overall_success",
    "failure_stage",
    "failure_reason",
    "exception_type",
    "exception_message",
    "execution_time",
]


def log_to_row(log: EvaluationLog, *, environment: str, trial_context: dict[str, Any]) -> dict[str, Any]:
    """Convert an EvaluationLog and trial context into one CSV row."""

    return {
        "experiment_id": log.experiment_id,
        "seed": log.seed,
        "environment": environment,
        "config_path": log.config_path,
        "kick_leg": trial_context.get("kick_leg", ""),
        "direction_deg": trial_context.get("direction_deg", ""),
        "strength": trial_context.get("strength", ""),
        "ball_initial_x": log.initial_ball_position[0],
        "ball_initial_y": log.initial_ball_position[1],
        "ball_initial_z": log.initial_ball_position[2],
        "ball_final_x": log.final_ball_position[0],
        "ball_final_y": log.final_ball_position[1],
        "ball_final_z": log.final_ball_position[2],
        "ball_distance": log.ball_distance,
        "maximum_ball_speed": log.maximum_ball_speed,
        "maximum_ball_z_speed": log.maximum_ball_z_speed,
        "ball_peak_height": log.ball_peak_height,
        "direction_error_deg": log.direction_error_deg,
        "effective_contact": log.effective_contact,
        "contact_success": log.success["contact_success"],
        "direction_success": log.success["direction_success"],
        "goal_success": log.success["goal_success"],
        "stability_success": log.success["stability_success"],
        "chip_success": log.success.get("chip_success", True),
        "robot_fell": log.robot_fell,
        "recovery_time": log.recovery_time if log.recovery_time is not None else "",
        "overall_success": log.success["overall_success"],
        "failure_stage": log.failure_stage,
        "failure_reason": log.failure_reason,
        "exception_type": log.exception_type,
        "exception_message": log.exception_message,
        "execution_time": log.execution_time,
    }


def write_trials_csv(
    path: str | Path,
    rows: list[dict[str, Any]],
    *,
    columns: list[str] | None = None,
) -> None:
    """Write batch trial rows to CSV."""

    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = columns or CSV_COLUMNS
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})

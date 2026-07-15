"""Integration tests for batch evaluation pipeline."""

from __future__ import annotations

from pathlib import Path

import pytest

from common.config_loader import load_config
from project3_kick_control.evaluation.batch_runner import BatchRunner, apply_trial_perturbation
from project3_kick_control.evaluation.csv_writer import CSV_COLUMNS, write_trials_csv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "default_kick.yaml"
BATCH_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "batch_test.yaml"
MUJOCO_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "mujoco_kick.yaml"


def test_apply_trial_perturbation_changes_ball_position() -> None:
    config = load_config(DEFAULT_CONFIG)
    config["batch"] = {
        "ball_position_noise_xy": 0.05,
        "joint_position_noise": 0.01,
        "torso_orientation_noise_deg": 1.0,
    }
    base_ball = list(config["ball"]["initial_position"])

    perturbed_a = apply_trial_perturbation(config, seed=42)
    perturbed_b = apply_trial_perturbation(config, seed=43)

    assert perturbed_a["ball"]["initial_position"] != base_ball
    assert perturbed_a["ball"]["initial_position"] != perturbed_b["ball"]["initial_position"]


def test_batch_runner_mock_completes_all_trials(tmp_path: Path) -> None:
    runner = BatchRunner(BATCH_CONFIG, environment="mock", output_dir=tmp_path)
    result = runner.run(trials=5)

    assert len(result.logs) == 5
    assert Path(result.csv_path).exists()
    assert Path(result.report_paths["summary_json"]).exists()
    assert Path(result.report_paths["summary_md"]).exists()
    assert Path(result.report_paths["contact_success_rate"]).exists()
    assert Path(result.report_paths["direction_error"]).exists()


def test_batch_runner_mujoco_records_failures_without_crashing(tmp_path: Path) -> None:
    runner = BatchRunner(DEFAULT_CONFIG, environment="mujoco", output_dir=tmp_path)
    result = runner.run(trials=3)

    assert len(result.logs) == 3
    assert all(log.exception_type for log in result.logs)
    assert all("mujoco_model_missing" in log.failure_reason for log in result.logs)
    assert Path(result.csv_path).exists()


def test_batch_runner_mujoco_placeholder_completes_trials(tmp_path: Path) -> None:
    runner = BatchRunner(MUJOCO_CONFIG, environment="mujoco", output_dir=tmp_path)
    result = runner.run(trials=3)

    assert len(result.logs) == 3
    assert Path(result.csv_path).exists()
    assert all(log.exception_type == "" for log in result.logs)


def test_csv_writer_writes_required_columns(tmp_path: Path) -> None:
    csv_path = tmp_path / "trials.csv"
    row = {column: "" for column in CSV_COLUMNS}
    row.update({"experiment_id": "trial-0001", "seed": 42, "environment": "mock"})

    write_trials_csv(csv_path, [row])

    content = csv_path.read_text(encoding="utf-8")
    assert "experiment_id" in content
    assert "overall_success" in content
    assert "recovery_time" in content

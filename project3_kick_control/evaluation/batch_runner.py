"""Batch trial runner for mock and future MuJoCo environments."""

from __future__ import annotations

import copy
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from common.config_loader import load_config
from common.interfaces import EvaluationLog, TaskCommand
from project3_kick_control.adapters.mock_adapter import MockAdapter
from project3_kick_control.adapters.mujoco_adapter import MuJoCoAdapter
from project3_kick_control.evaluation.csv_writer import log_to_row, write_trials_csv
from project3_kick_control.evaluation.evaluator import Evaluator
from project3_kick_control.evaluation.report_generator import ReportGenerator


@dataclass(frozen=True)
class BatchResult:
    """Artifacts produced by one batch run."""

    logs: list[EvaluationLog]
    csv_path: str
    report_paths: dict[str, str]


class BatchRunner:
    """Run repeated kick trials and write CSV/report outputs."""

    def __init__(
        self,
        config_path: str | Path,
        *,
        environment: str = "mock",
        output_dir: str | Path = "outputs",
    ) -> None:
        self.config_path = Path(config_path)
        self.base_config = load_config(self.config_path)
        self.environment = environment
        self.output_dir = Path(output_dir)

    def run(self, trials: int) -> BatchResult:
        """Execute batch trials and generate output artifacts."""

        logs: list[EvaluationLog] = []
        rows: list[dict[str, Any]] = []
        seed_start = int(self.base_config.get("batch", {}).get("seed_start", self.base_config["experiment"]["seed"]))

        for index in range(trials):
            seed = seed_start + index
            experiment_id = f"trial-{index + 1:04d}"
            trial_config = apply_trial_perturbation(self.base_config, seed)
            trial_context = {
                "kick_leg": trial_config["kick"]["leg"],
                "direction_deg": trial_config["kick"]["direction_deg"],
                "strength": trial_config["kick"]["strength"],
            }
            try:
                log = self._run_single_trial(
                    trial_config=trial_config,
                    seed=seed,
                    experiment_id=experiment_id,
                )
            except Exception as exc:
                log = self._failure_log(
                    trial_config=trial_config,
                    seed=seed,
                    experiment_id=experiment_id,
                    exception=exc,
                )
            logs.append(log)
            rows.append(log_to_row(log, environment=self.environment, trial_context=trial_context))

        csv_path = self.output_dir / "logs" / "trials.csv"
        write_trials_csv(csv_path, rows)
        report_paths = ReportGenerator(self.output_dir).generate(
            logs,
            environment=self.environment,
            config_path=str(self.config_path),
            csv_path=str(csv_path),
        )
        return BatchResult(logs=logs, csv_path=str(csv_path), report_paths=report_paths)

    def _run_single_trial(
        self,
        *,
        trial_config: dict[str, Any],
        seed: int,
        experiment_id: str,
    ) -> EvaluationLog:
        if self.environment == "mock":
            adapter = MockAdapter(trial_config, self.config_path)
            return adapter.run_kick(seed=seed, experiment_id=experiment_id, config=trial_config)
        if self.environment == "mujoco":
            adapter = MuJoCoAdapter(trial_config, self.config_path)
            return adapter.run_kick(seed=seed, experiment_id=experiment_id, config=trial_config)
        raise ValueError(f"Unsupported environment: {self.environment}")

    def _failure_log(
        self,
        *,
        trial_config: dict[str, Any],
        seed: int,
        experiment_id: str,
        exception: Exception,
    ) -> EvaluationLog:
        evaluator = Evaluator(trial_config, self.config_path)
        command = TaskCommand(
            command_id=f"cmd-{experiment_id}",
            timestamp=0.0,
            command_type="KICK",
            kick_leg=trial_config["kick"]["leg"],
            kick_direction_deg=float(trial_config["kick"]["direction_deg"]),
            kick_strength=float(trial_config["kick"]["strength"]),
            target_position=list(trial_config["goal"]["center"]),
            timeout=float(trial_config["simulation"]["max_duration"]),
        )
        return evaluator.evaluate(
            history=[],
            command=command,
            seed=seed,
            execution_time=0.0,
            experiment_id=experiment_id,
            failure_stage="BATCH_RUNNER",
            failure_reason=str(exception),
            exception=exception,
        )


def apply_trial_perturbation(config: dict[str, Any], seed: int) -> dict[str, Any]:
    """Return a deep-copied config with small random perturbations applied."""

    trial_config = copy.deepcopy(config)
    batch = trial_config.get("batch", {})
    rng = random.Random(seed)

    ball_noise = float(batch.get("ball_position_noise_xy", 0.0))
    if ball_noise > 0.0:
        trial_config["ball"]["initial_position"][0] += rng.uniform(-ball_noise, ball_noise)
        trial_config["ball"]["initial_position"][1] += rng.uniform(-ball_noise, ball_noise)

    joint_noise = float(batch.get("joint_position_noise", 0.0))
    prepare = trial_config.get("keyframes", {}).get("PREPARE", {})
    joint_positions = prepare.get("joint_positions", {})
    if joint_noise > 0.0 and isinstance(joint_positions, dict):
        for joint_name in joint_positions:
            joint_positions[joint_name] = float(joint_positions[joint_name]) + rng.uniform(
                -joint_noise, joint_noise
            )

    orientation_noise_deg = float(batch.get("torso_orientation_noise_deg", 0.0))
    if orientation_noise_deg > 0.0:
        trial_config.setdefault("trial_perturbation", {})
        trial_config["trial_perturbation"]["torso_orientation_noise_deg"] = rng.uniform(
            -orientation_noise_deg, orientation_noise_deg
        )

    contact_noise = float(batch.get("contact_noise", 0.0))
    if contact_noise > 0.0:
        trial_config["mock"]["contact_noise_std"] = float(trial_config["mock"]["contact_noise_std"]) + abs(
            rng.gauss(0.0, contact_noise)
        )

    if trial_config.get("kick", {}).get("random_aim_in_goal") and not trial_config.get("robot", {}).get(
        "face_goal"
    ):
        from project3_kick_control.control.kick_aim import resolve_kick_direction_deg

        trial_config["kick"]["direction_deg"] = resolve_kick_direction_deg(trial_config, seed=seed)

    presets = trial_config.get("robot", {}).get("spawn_presets")
    if not isinstance(presets, list) or not presets:
        presets = trial_config.get("robot", {}).get("chip_spawn_presets")
    if isinstance(presets, list) and presets:
        preset = presets[int(seed) % len(presets)]
        if isinstance(preset, dict) and "spawn_position" in preset:
            spawn = [float(value) for value in preset["spawn_position"]]
            trial_config["robot"]["spawn_position"] = spawn
            ball_offset = preset.get("ball_offset", [0.28, -0.08, 0.0])
            trial_config["robot"]["ball_offset"] = [
                float(ball_offset[0]),
                float(ball_offset[1]),
            ]
            label = preset.get("label")
            if label:
                trial_config["robot"]["spawn_preset_label"] = str(label)

    if trial_config.get("robot", {}).get("face_goal"):
        from project3_kick_control.control.kick_aim import configure_t1_spawn_facing_goal

        configure_t1_spawn_facing_goal(trial_config, seed=seed)

    return trial_config

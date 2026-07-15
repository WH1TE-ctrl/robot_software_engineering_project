"""Integration tests for the stage-5 Mock environment."""

from __future__ import annotations

import json
from pathlib import Path

from common.config_loader import load_config
from common.interfaces import RobotAction
from project3_kick_control.adapters.mock_adapter import MockAdapter
from project3_kick_control.cli import main
from project3_kick_control.environment.mock_env import MockKickEnvironment

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "default_kick.yaml"


def test_mock_environment_reset_returns_world_state() -> None:
    config = load_config(DEFAULT_CONFIG)
    env = MockKickEnvironment()

    state = env.reset(config, seed=42)

    assert state.ball_position == [0.35, -0.08, 0.11]
    assert state.goal_position == [3.0, 0.0, 0.5]
    assert state.joint_names


def test_mock_kick_moves_ball_with_forced_success() -> None:
    config = load_config(DEFAULT_CONFIG)
    config["mock"]["success_probability"] = 1.0
    config["mock"]["fall_probability"] = 0.0
    config["mock"]["direction_noise_deg"] = 0.0
    config["mock"]["speed_noise_std"] = 0.0
    env = MockKickEnvironment()
    initial = env.reset(config, seed=42)
    env.apply_action(
        RobotAction(
            action_id="action-test",
            timestamp=0.0,
            action_type="KICK",
            kick_direction_deg=0.0,
            kick_strength=0.7,
            status="RUNNING",
        )
    )

    for _ in range(50):
        state = env.step()

    assert state.ball_position[0] > initial.ball_position[0]
    assert env.contact_happened is True


def test_mock_adapter_outputs_evaluation_log() -> None:
    config = load_config(DEFAULT_CONFIG)
    config["mock"]["success_probability"] = 1.0
    config["mock"]["fall_probability"] = 0.0
    config["mock"]["direction_noise_deg"] = 0.0
    config["mock"]["speed_noise_std"] = 0.0
    adapter = MockAdapter(config=config, config_path=DEFAULT_CONFIG)

    log = adapter.run_kick(seed=42)

    assert log.effective_contact is True
    assert log.success["contact_success"] is True
    assert log.ball_distance > 0.5
    assert log.exception_type == ""
    fsm_states = [item["state"] for item in log.state_history if item.get("type") == "fsm"]
    assert "PREPARE" in fsm_states
    assert "CONTACT" in fsm_states


def test_mock_no_contact_failure_mode_is_recorded() -> None:
    config = load_config(DEFAULT_CONFIG)
    config["mock"]["failure_mode"] = "no_contact"
    config["mock"]["fall_probability"] = 0.0
    adapter = MockAdapter(config=config, config_path=DEFAULT_CONFIG)

    log = adapter.run_kick(seed=42)

    assert log.effective_contact is False
    assert log.failure_stage == "CONTACT"
    assert log.failure_reason in {"mock_no_contact", "no_effective_contact"}


def test_cli_writes_output_file(tmp_path: Path) -> None:
    output = tmp_path / "evaluation.json"

    exit_code = main(
        [
            "--env",
            "mock",
            "--config",
            str(DEFAULT_CONFIG),
            "--seed",
            "42",
            "--output",
            str(output),
        ]
    )

    assert exit_code == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["experiment_id"] == "mock-trial-0001"
    assert "success" in payload

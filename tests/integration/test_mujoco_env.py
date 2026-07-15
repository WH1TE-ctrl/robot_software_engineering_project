"""Unit and integration tests for the MuJoCo kick environment."""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from common.config_loader import load_config
from common.exceptions import EnvironmentError
from project3_kick_control.adapters.mujoco_adapter import MuJoCoAdapter
from project3_kick_control.environment.base_env import BaseKickEnvironment
from project3_kick_control.environment.mock_env import MockKickEnvironment
from project3_kick_control.environment.mujoco_env import MujocoKickEnvironment, resolve_model_path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "default_kick.yaml"
MUJOCO_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "mujoco_kick.yaml"


def test_environment_interface_methods_match() -> None:
    mock_methods = {
        name
        for name, member in inspect.getmembers(MockKickEnvironment, predicate=inspect.isfunction)
        if not name.startswith("_")
    }
    mujoco_methods = {
        name
        for name, member in inspect.getmembers(MujocoKickEnvironment, predicate=inspect.isfunction)
        if not name.startswith("_")
    }
    required = {name for name, _ in inspect.getmembers(BaseKickEnvironment, predicate=inspect.isfunction) if not name.startswith("_")}

    assert required.issubset(mock_methods)
    assert required.issubset(mujoco_methods)


def test_resolve_model_path_empty_raises_clear_error() -> None:
    config = load_config(DEFAULT_CONFIG)

    with pytest.raises(EnvironmentError, match="mujoco_model_missing"):
        resolve_model_path(config)


def test_mujoco_placeholder_reset_and_step() -> None:
    config = load_config(MUJOCO_CONFIG)
    config["mock"]["success_probability"] = 1.0
    config["mock"]["fall_probability"] = 0.0
    config["mock"]["direction_noise_deg"] = 0.0
    config["mock"]["speed_noise_std"] = 0.0
    env = MujocoKickEnvironment()

    initial = env.reset(config, seed=42)
    next_state = env.step()

    assert initial.ball_position == [0.35, -0.08, 0.11]
    assert next_state.timestamp > initial.timestamp
    assert len(next_state.joint_names) == 6
    env.close()


def test_mujoco_adapter_model_missing_returns_evaluation_log() -> None:
    config = load_config(DEFAULT_CONFIG)
    adapter = MuJoCoAdapter(config=config, config_path=DEFAULT_CONFIG)

    log = adapter.run_kick(seed=42, experiment_id="mujoco-missing-model")

    assert log.experiment_id == "mujoco-missing-model"
    assert log.exception_type == "EnvironmentError"
    assert "mujoco_model_missing" in log.failure_reason


def test_mujoco_adapter_runs_placeholder_trial() -> None:
    config = load_config(MUJOCO_CONFIG)
    config["simulation"]["record_video"] = False
    config["mock"]["success_probability"] = 1.0
    config["mock"]["fall_probability"] = 0.0
    config["mock"]["direction_noise_deg"] = 0.0
    config["mock"]["speed_noise_std"] = 0.0
    adapter = MuJoCoAdapter(config=config, config_path=MUJOCO_CONFIG)

    log = adapter.run_kick(seed=42, experiment_id="mujoco-placeholder-001")

    assert log.experiment_id == "mujoco-placeholder-001"
    assert log.exception_type == ""
    assert log.effective_contact is True
    assert log.ball_distance > 0.0
    fsm_states = [item["state"] for item in log.state_history if item.get("type") == "fsm"]
    assert "CONTACT" in fsm_states

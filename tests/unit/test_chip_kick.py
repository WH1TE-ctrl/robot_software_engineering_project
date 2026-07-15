"""Unit tests for chip / high-kick support."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from common.config_loader import load_config
from common.interfaces import TaskCommand
from project3_kick_control.control.kick_aim import chip_params, is_chip_kick
from project3_kick_control.control.t1_kick_targets import build_phase_targets
from project3_kick_control.environment.mock_env import MockKickEnvironment
from project3_kick_control.environment.t1_scene import T1_ACTUATOR_ORDER
from project3_kick_control.evaluation.evaluator import Evaluator
from project3_kick_control.evaluation.metrics import (
    ball_peak_height,
    chip_loft_success,
    maximum_ball_z_speed,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CHIP_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "mock_chip_kick.yaml"
T1_CHIP_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "t1_chip_kick.yaml"
FLAT_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "default_kick.yaml"
T1_FLAT_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "t1_kick.yaml"


def test_load_chip_configs() -> None:
    mock_cfg = load_config(CHIP_CONFIG)
    t1_cfg = load_config(T1_CHIP_CONFIG)

    assert is_chip_kick(mock_cfg)
    assert is_chip_kick(t1_cfg)
    assert not is_chip_kick(load_config(FLAT_CONFIG))
    assert chip_params(t1_cfg)["target_loft_deg"] == pytest.approx(
        float(t1_cfg["kick"]["chip"]["target_loft_deg"])
    )
    assert t1_cfg["evaluation"]["minimum_ball_z_speed"] == pytest.approx(0.8)


def test_chip_targets_raise_swing_and_pitch_ankle() -> None:
    flat = build_phase_targets(load_config(T1_FLAT_CONFIG))
    chip = build_phase_targets(load_config(T1_CHIP_CONFIG))
    ank = T1_ACTUATOR_ORDER.index("Right_Ankle_Pitch")
    hip = T1_ACTUATOR_ORDER.index("Right_Hip_Pitch")

    assert chip["contact"][ank] < flat["contact"][ank]
    assert chip["lift_leg"][hip] > flat["lift_leg"][hip]


def test_mock_chip_produces_positive_vz_and_peak() -> None:
    config = load_config(CHIP_CONFIG)
    env = MockKickEnvironment()
    state = env.reset(config, seed=7)
    command = TaskCommand(
        command_id="cmd-chip",
        timestamp=0.0,
        command_type="KICK",
        kick_leg=config["kick"]["leg"],
        kick_direction_deg=0.0,
        kick_strength=float(config["kick"]["strength"]),
        target_position=list(config["goal"]["center"]),
        timeout=float(config["simulation"]["max_duration"]),
    )
    from common.enums import ActionType
    from common.interfaces import RobotAction

    history = [state]
    kicked = False
    dt = float(config["simulation"]["timestep"])
    for _ in range(2500):
        action = RobotAction(
            action_id="kick",
            timestamp=state.timestamp,
            action_type=ActionType.KICK if not kicked else ActionType.JOINT_POSITION,
            kick_leg=command.kick_leg,
            kick_direction_deg=command.kick_direction_deg,
            kick_strength=command.kick_strength,
        )
        env.apply_action(action)
        state = env.step(dt)
        history.append(state)
        if env.contact_happened:
            kicked = True
        if state.timestamp > 3.0:
            break

    assert env.contact_happened
    max_vz = maximum_ball_z_speed(history)
    peak = ball_peak_height(history)
    assert max_vz >= float(config["evaluation"]["minimum_ball_z_speed"])
    assert peak >= float(config["evaluation"]["minimum_peak_height"])
    assert chip_loft_success(
        max_z_speed=max_vz,
        peak_height=peak,
        fell_within_window=False,
        config=config,
    )


def test_evaluator_reports_chip_metrics() -> None:
    config = load_config(CHIP_CONFIG)
    env = MockKickEnvironment()
    history = [env.reset(config, seed=3)]
    for _ in range(1800):
        from common.enums import ActionType
        from common.interfaces import RobotAction

        action = RobotAction(
            action_id="kick",
            timestamp=history[-1].timestamp,
            action_type=ActionType.KICK,
            kick_leg="right",
            kick_direction_deg=0.0,
            kick_strength=0.85,
        )
        env.apply_action(action)
        history.append(env.step(0.002))
        if history[-1].timestamp > 2.5:
            break

    evaluator = Evaluator(config, CHIP_CONFIG)
    log = evaluator.evaluate(
        history=history,
        command=TaskCommand(
            command_id="cmd",
            timestamp=0.0,
            command_type="KICK",
            kick_leg="right",
            kick_direction_deg=0.0,
            kick_strength=0.85,
            target_position=list(config["goal"]["center"]),
            timeout=6.0,
        ),
        seed=3,
        execution_time=0.01,
        experiment_id="chip-eval",
    )

    assert log.maximum_ball_z_speed >= 0.8
    assert log.ball_peak_height >= 0.3
    assert log.success["chip_success"] is True


def test_flat_kick_targets_unchanged_without_chip_mode() -> None:
    config = load_config(T1_FLAT_CONFIG)
    targets = build_phase_targets(config)
    assert np.isfinite(targets["contact"]).all()
    assert not is_chip_kick(config)

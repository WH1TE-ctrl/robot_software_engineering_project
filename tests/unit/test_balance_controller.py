"""Unit tests for simple posture feedback balance control."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from common.config_loader import load_config
from common.enums import KickState
from common.interfaces import TaskCommand
from project3_kick_control.control.balance_controller import (
    BalanceController,
    quaternion_to_roll_pitch,
)
from project3_kick_control.control.kick_controller import KickController
from project3_kick_control.environment.mock_env import MockKickEnvironment

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "default_kick.yaml"


def quat_from_roll_pitch(roll: float, pitch: float) -> list[float]:
    cr = math.cos(roll / 2.0)
    sr = math.sin(roll / 2.0)
    cp = math.cos(pitch / 2.0)
    sp = math.sin(pitch / 2.0)
    return [cr * cp, sr * cp, cr * sp, -sr * sp]


def make_world(config: dict):
    env = MockKickEnvironment()
    return env.reset(config, seed=42)


def make_command(config: dict) -> TaskCommand:
    return TaskCommand(
        command_id="cmd-balance-test",
        timestamp=0.0,
        command_type="KICK",
        kick_leg=config["kick"]["leg"],
        kick_direction_deg=config["kick"]["direction_deg"],
        kick_strength=config["kick"]["strength"],
        target_position=config["goal"]["center"],
        timeout=config["simulation"]["max_duration"],
    )


def test_quaternion_to_roll_pitch_round_trip() -> None:
    roll = math.radians(10.0)
    pitch = math.radians(-5.0)

    computed_roll, computed_pitch = quaternion_to_roll_pitch(quat_from_roll_pitch(roll, pitch))

    assert computed_roll == pytest.approx(roll)
    assert computed_pitch == pytest.approx(pitch)


def test_balance_correction_is_limited() -> None:
    config = load_config(DEFAULT_CONFIG)
    world = make_world(config)
    world.torso_orientation = quat_from_roll_pitch(math.radians(20.0), math.radians(10.0))
    controller = BalanceController(config)

    correction = controller.compute_correction(
        world,
        support_leg="left",
        phase="SHIFT_WEIGHT",
    )

    assert correction.enabled is True
    assert correction.failure_reason == ""
    assert abs(correction.support_hip_roll_correction) <= config["balance"]["maximum_correction"]
    assert abs(correction.torso_pitch_correction) <= config["balance"]["maximum_correction"]


def test_balance_disabled_phase_outputs_zero() -> None:
    config = load_config(DEFAULT_CONFIG)
    world = make_world(config)
    world.torso_orientation = quat_from_roll_pitch(math.radians(10.0), 0.0)
    controller = BalanceController(config)

    correction = controller.compute_correction(world, support_leg="left", phase="CONTACT")

    assert correction.enabled is False
    assert correction.support_hip_roll_correction == 0.0
    assert correction.support_ankle_roll_correction == 0.0


def test_support_contact_lost_returns_failure_reason() -> None:
    config = load_config(DEFAULT_CONFIG)
    world = make_world(config)
    world.left_foot_contact = False
    controller = BalanceController(config)

    correction = controller.compute_correction(world, support_leg="left", phase="SHIFT_WEIGHT")

    assert correction.support_contact_lost is True
    assert correction.failure_reason == "left_support_contact_lost"


def test_severe_deviation_returns_failure_reason() -> None:
    config = load_config(DEFAULT_CONFIG)
    world = make_world(config)
    world.torso_orientation = quat_from_roll_pitch(math.radians(45.0), 0.0)
    controller = BalanceController(config)

    correction = controller.compute_correction(world, support_leg="left", phase="SHIFT_WEIGHT")

    assert correction.severe_deviation is True
    assert correction.failure_reason == "torso_roll_exceeds_limit"


def test_kick_controller_applies_balance_correction() -> None:
    config = load_config(DEFAULT_CONFIG)
    world = make_world(config)
    command = make_command(config)
    controller = KickController(config)

    nominal = controller.compute_action(
        fsm_state=KickState.SHIFT_WEIGHT,
        phase_time=0.2,
        world_state=world,
        command=command,
    )
    controller.reset_all_phases()
    world.torso_orientation = quat_from_roll_pitch(math.radians(10.0), 0.0)
    corrected = controller.compute_action(
        fsm_state=KickState.SHIFT_WEIGHT,
        phase_time=0.2,
        world_state=world,
        command=command,
    )

    assert corrected.target_positions[0] != pytest.approx(nominal.target_positions[0])

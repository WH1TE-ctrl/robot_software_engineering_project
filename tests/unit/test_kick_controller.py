"""Unit tests for the stage-9 kick controller."""

from __future__ import annotations

from pathlib import Path

import pytest

from common.config_loader import load_config
from common.enums import ActionType, KickState
from common.exceptions import ControlError
from common.interfaces import TaskCommand
from project3_kick_control.control.kick_controller import KickController
from project3_kick_control.environment.mock_env import MockKickEnvironment

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "default_kick.yaml"


def make_command(config: dict, *, strength: float | None = None, direction: float | None = None) -> TaskCommand:
    return TaskCommand(
        command_id="cmd-controller-test",
        timestamp=0.0,
        command_type="KICK",
        kick_leg=config["kick"]["leg"],
        kick_direction_deg=config["kick"]["direction_deg"] if direction is None else direction,
        kick_strength=config["kick"]["strength"] if strength is None else strength,
        target_position=config["goal"]["center"],
        timeout=config["simulation"]["max_duration"],
    )


def test_prepare_state_outputs_joint_position_action() -> None:
    config = load_config(DEFAULT_CONFIG)
    env = MockKickEnvironment()
    world = env.reset(config, seed=42)
    controller = KickController(config)

    action = controller.compute_action(
        fsm_state=KickState.PREPARE,
        phase_time=0.1,
        world_state=world,
        command=make_command(config),
    )

    assert action.action_type == ActionType.JOINT_POSITION
    assert action.joint_names == world.joint_names
    assert len(action.target_positions) == len(world.joint_names)
    assert controller.last_debug is not None
    assert controller.last_debug.keyframe == "PREPARE"


def test_contact_state_outputs_kick_action() -> None:
    config = load_config(DEFAULT_CONFIG)
    env = MockKickEnvironment()
    world = env.reset(config, seed=42)
    controller = KickController(config)

    action = controller.compute_action(
        fsm_state=KickState.CONTACT,
        phase_time=0.01,
        world_state=world,
        command=make_command(config),
    )

    assert action.action_type == ActionType.KICK
    assert action.kick_strength == pytest.approx(0.7)


def test_strength_changes_forward_swing_duration_and_target() -> None:
    config = load_config(DEFAULT_CONFIG)
    env = MockKickEnvironment()
    world = env.reset(config, seed=42)
    controller = KickController(config)

    weak = controller.compute_action(
        fsm_state=KickState.FORWARD_SWING,
        phase_time=0.05,
        world_state=world,
        command=make_command(config, strength=0.3),
    )
    controller.reset_all_phases()
    strong = controller.compute_action(
        fsm_state=KickState.FORWARD_SWING,
        phase_time=0.05,
        world_state=world,
        command=make_command(config, strength=0.95),
    )

    assert strong.duration < weak.duration
    assert strong.target_positions[2] != pytest.approx(weak.target_positions[2])


def test_direction_changes_placeholder_yaw_joint() -> None:
    config = load_config(DEFAULT_CONFIG)
    env = MockKickEnvironment()
    world = env.reset(config, seed=42)
    controller = KickController(config)

    straight = controller.compute_action(
        fsm_state=KickState.CONTACT,
        phase_time=0.1,
        world_state=world,
        command=make_command(config, direction=0.0),
    )
    controller.reset_all_phases()
    angled = controller.compute_action(
        fsm_state=KickState.CONTACT,
        phase_time=0.1,
        world_state=world,
        command=make_command(config, direction=30.0),
    )

    assert angled.target_positions[5] > straight.target_positions[5]


def test_rejects_world_state_joint_order_mismatch() -> None:
    config = load_config(DEFAULT_CONFIG)
    env = MockKickEnvironment()
    world = env.reset(config, seed=42)
    world.joint_names = list(reversed(world.joint_names))
    controller = KickController(config)

    with pytest.raises(ControlError, match="joint_names"):
        controller.compute_action(
            fsm_state=KickState.PREPARE,
            phase_time=0.1,
            world_state=world,
            command=make_command(config),
        )

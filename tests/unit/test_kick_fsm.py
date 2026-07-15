"""Unit tests for the stage-6 kick state machine."""

from __future__ import annotations

from pathlib import Path

from common.config_loader import load_config
from common.enums import ActionType, KickState
from common.interfaces import TaskCommand
from project3_kick_control.control.kick_fsm import KickStateMachine, STATE_SPECS
from project3_kick_control.environment.mock_env import MockKickEnvironment

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "default_kick.yaml"


def make_command(config: dict) -> TaskCommand:
    return TaskCommand(
        command_id="cmd-fsm-test",
        timestamp=0.0,
        command_type="KICK",
        kick_leg=config["kick"]["leg"],
        kick_direction_deg=config["kick"]["direction_deg"],
        kick_strength=config["kick"]["strength"],
        target_position=config["goal"]["center"],
        timeout=config["simulation"]["max_duration"],
    )


def test_state_specs_cover_required_states() -> None:
    required = {
        KickState.IDLE,
        KickState.PREPARE,
        KickState.SHIFT_WEIGHT,
        KickState.LIFT_LEG,
        KickState.BACK_SWING,
        KickState.FORWARD_SWING,
        KickState.CONTACT,
        KickState.RETRACT,
        KickState.RECOVER,
        KickState.STABLE,
        KickState.STOPPED,
        KickState.FAILED,
    }

    assert set(STATE_SPECS) == required


def test_normal_flow_reaches_stable() -> None:
    config = load_config(DEFAULT_CONFIG)
    env = MockKickEnvironment()
    world = env.reset(config, seed=42)
    fsm = KickStateMachine(config)
    fsm.start(make_command(config))

    for _ in range(200):
        action = fsm.update(world, dt=0.05)
        world = env.step(0.05)
        if fsm.is_terminal():
            break

    assert fsm.state == KickState.STABLE
    states = [item["state"] for item in fsm.get_history()]
    assert "PREPARE" in states
    assert "CONTACT" in states
    assert "STABLE" in states


def test_contact_state_outputs_kick_action() -> None:
    config = load_config(DEFAULT_CONFIG)
    env = MockKickEnvironment()
    world = env.reset(config, seed=42)
    fsm = KickStateMachine(config)
    fsm.start(make_command(config))
    action_types = []

    for _ in range(100):
        action = fsm.update(world, dt=0.05)
        action_types.append(action.action_type)
        world = env.step(0.05)
        if fsm.state == KickState.RETRACT:
            break

    assert ActionType.KICK in action_types


def test_stop_enters_stopped_state() -> None:
    config = load_config(DEFAULT_CONFIG)
    fsm = KickStateMachine(config)
    fsm.start(make_command(config))

    action = fsm.handle_stop()

    assert fsm.state == KickState.STOPPED
    assert action.action_type == ActionType.STOP
    assert fsm.is_terminal() is True


def test_reset_returns_to_idle() -> None:
    config = load_config(DEFAULT_CONFIG)
    fsm = KickStateMachine(config)
    fsm.start(make_command(config))
    fsm.handle_stop()

    action = fsm.handle_reset()

    assert fsm.state == KickState.IDLE
    assert action.action_type == ActionType.RESET
    assert fsm.is_terminal() is False


def test_state_timeout_enters_failed() -> None:
    config = load_config(DEFAULT_CONFIG)
    config["fsm"] = {"state_timeouts": {"PREPARE": 0.01}}
    env = MockKickEnvironment()
    world = env.reset(config, seed=42)
    fsm = KickStateMachine(config)
    fsm.start(make_command(config))

    action = fsm.update(world, dt=0.02)

    assert fsm.state == KickState.FAILED
    assert action.action_type == ActionType.STOP
    assert fsm.failure_stage == "PREPARE"
    assert fsm.failure_reason == "state_timeout"

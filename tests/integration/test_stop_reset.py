"""Integration tests for STOP and RESET command handling (AT-008 / AT-009)."""

from __future__ import annotations

from pathlib import Path

from common.config_loader import load_config
from common.enums import ActionType, KickState
from common.interfaces import TaskCommand
from project3_kick_control.control.kick_fsm import KickStateMachine

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "default_kick.yaml"


def _make_command(config: dict) -> TaskCommand:
    return TaskCommand(
        command_id="cmd-stop-reset",
        timestamp=0.0,
        command_type="KICK",
        kick_leg=config["kick"]["leg"],
        kick_direction_deg=config["kick"]["direction_deg"],
        kick_strength=config["kick"]["strength"],
        target_position=config["goal"]["center"],
        timeout=config["simulation"]["max_duration"],
    )


def test_stop_from_active_state_enters_stopped() -> None:
    config = load_config(DEFAULT_CONFIG)
    fsm = KickStateMachine(config)
    fsm.start(_make_command(config))

    action = fsm.handle_stop()

    assert fsm.state == KickState.STOPPED
    assert action.action_type == ActionType.STOP
    assert fsm.is_terminal() is True


def test_reset_after_stop_returns_to_idle() -> None:
    config = load_config(DEFAULT_CONFIG)
    fsm = KickStateMachine(config)
    fsm.start(_make_command(config))
    fsm.handle_stop()

    action = fsm.handle_reset()

    assert fsm.state == KickState.IDLE
    assert action.action_type == ActionType.RESET
    assert fsm.is_terminal() is False

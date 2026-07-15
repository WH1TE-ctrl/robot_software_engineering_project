"""Unit tests for ResidualKickController."""

from __future__ import annotations

import numpy as np

from common.config_loader import load_config
from common.enums import KickState
from common.interfaces import TaskCommand, WorldState
from project3_kick_control.control.residual_kick_controller import ResidualKickController

CONFIG = "project3_kick_control/configs/residual_kick.yaml"


def _world_state() -> WorldState:
    return WorldState(
        timestamp=0.0,
        step_index=0,
        joint_names=[f"joint_{index:02d}" for index in range(6)],
        joint_positions=[0.0] * 6,
        joint_velocities=[0.0] * 6,
        joint_torques=[0.0] * 6,
        torso_position=[0.0, 0.0, 0.75],
        torso_orientation=[1.0, 0.0, 0.0, 0.0],
        torso_linear_velocity=[0.0, 0.0, 0.0],
        torso_angular_velocity=[0.0, 0.0, 0.0],
        left_foot_contact=True,
        right_foot_contact=True,
        ball_position=[0.35, -0.08, 0.11],
        ball_velocity=[0.0, 0.0, 0.0],
        goal_position=[3.0, 0.0, 0.5],
        goal_width=1.5,
        goal_height=1.0,
        field_bounds=[-1.0, 4.0, -2.0, 2.0],
        simulation_status="RUNNING",
    )


def test_residual_changes_target_within_limit() -> None:
    config = load_config(CONFIG)
    controller = ResidualKickController(config)
    state = _world_state()
    command = TaskCommand(
        command_id="test",
        timestamp=0.0,
        command_type="KICK",
        kick_leg="right",
        kick_direction_deg=0.0,
        kick_strength=0.75,
        target_position=[3.0, 0.0, 0.5],
        timeout=8.0,
    )
    base_action = controller.compute_action(
        fsm_state=KickState.PREPARE,
        phase_time=0.0,
        world_state=state,
        command=command,
    )
    residual_action = controller.compute_action(
        fsm_state=KickState.PREPARE,
        phase_time=0.0,
        world_state=state,
        command=command,
        residual=np.ones(6),
    )
    base = np.asarray(base_action.target_positions)
    corrected = np.asarray(residual_action.target_positions)
    delta = corrected - base
    assert np.all(np.abs(delta) <= config["rl"]["max_residual"] + 1e-9)

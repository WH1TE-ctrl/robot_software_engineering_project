"""Unit tests for stage-3 public interfaces."""

from __future__ import annotations

import json

import pytest

from common.enums import ActionStatus, ActionType, SimulationStatus, TaskCommandType
from common.exceptions import InterfaceValidationError
from common.interfaces import EvaluationLog, RobotAction, TaskCommand, WorldState


def make_world_state() -> WorldState:
    return WorldState(
        timestamp=1.25,
        step_index=250,
        joint_names=["joint_00", "joint_01"],
        joint_positions=[0.0, 0.1],
        joint_velocities=[0.0, -0.2],
        joint_torques=[0.0, 1.5],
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
        simulation_status=SimulationStatus.RUNNING,
    )


def make_robot_action() -> RobotAction:
    return RobotAction(
        action_id="action-0001",
        timestamp=1.4,
        action_type=ActionType.KICK,
        joint_names=["joint_00", "joint_01"],
        target_positions=[0.1, -0.3],
        target_velocities=[0.0, 0.0],
        duration=0.2,
        kick_leg="right",
        kick_direction_deg=0.0,
        kick_strength=0.7,
        status=ActionStatus.RUNNING,
    )


def make_task_command() -> TaskCommand:
    return TaskCommand(
        command_id="cmd-0001",
        timestamp=0.0,
        command_type=TaskCommandType.KICK,
        kick_leg="right",
        kick_direction_deg=0.0,
        kick_strength=0.7,
        target_position=[3.0, 0.0, 0.5],
        timeout=8.0,
        metadata={"experiment_id": "trial-0001"},
    )


def make_evaluation_log() -> EvaluationLog:
    return EvaluationLog(
        experiment_id="trial-0001",
        command_id="cmd-0001",
        seed=42,
        config_path="project3_kick_control/configs/default_kick.yaml",
        start_time=0.0,
        end_time=4.2,
        execution_time=4.2,
        initial_ball_position=[0.35, -0.08, 0.11],
        final_ball_position=[2.9, -0.02, 0.11],
        maximum_ball_speed=2.1,
        ball_distance=2.55,
        direction_error_deg=3.5,
        effective_contact=True,
        scored=True,
        robot_fell=False,
        recovery_time=1.1,
        success={
            "contact_success": True,
            "direction_success": True,
            "goal_success": True,
            "stability_success": True,
            "overall_success": True,
        },
        state_history=[
            {"time": 0.0, "state": "IDLE"},
            {"time": 2.0, "state": "CONTACT"},
            {"time": 4.2, "state": "STABLE"},
        ],
    )


def test_world_state_json_round_trip() -> None:
    state = make_world_state()
    payload = state.to_dict()

    assert payload["interface_version"] == "1.0"
    assert payload["simulation_status"] == "RUNNING"

    restored = WorldState.from_json(state.to_json())

    assert restored.to_dict() == payload


def test_robot_action_json_round_trip() -> None:
    action = make_robot_action()
    payload = json.loads(action.to_json())

    assert payload["action_type"] == "KICK"
    assert payload["status"] == "RUNNING"
    assert payload["kick_leg"] == "right"

    restored = RobotAction.from_dict(payload)

    assert restored.to_dict() == payload


def test_task_command_json_round_trip() -> None:
    command = make_task_command()
    payload = command.to_dict()

    assert payload["command_type"] == "KICK"
    assert payload["target_position"] == [3.0, 0.0, 0.5]

    restored = TaskCommand.from_json(command.to_json())

    assert restored.to_dict() == payload


def test_evaluation_log_json_round_trip() -> None:
    log = make_evaluation_log()
    payload = log.to_dict()

    assert payload["success"]["overall_success"] is True
    assert payload["direction_error_deg"] == 3.5

    restored = EvaluationLog.from_json(log.to_json())

    assert restored.to_dict() == payload


def test_world_state_rejects_joint_length_mismatch() -> None:
    with pytest.raises(InterfaceValidationError, match="List lengths"):
        WorldState(
            **{
                **make_world_state().to_dict(),
                "joint_positions": [0.0],
            }
        )


def test_world_state_rejects_nan() -> None:
    with pytest.raises(InterfaceValidationError, match="finite"):
        WorldState(
            **{
                **make_world_state().to_dict(),
                "ball_velocity": [float("nan"), 0.0, 0.0],
            }
        )


def test_robot_action_rejects_target_without_joint_names() -> None:
    with pytest.raises(InterfaceValidationError, match="joint_names"):
        RobotAction(
            action_id="action-0002",
            timestamp=0.0,
            action_type="JOINT_POSITION",
            target_positions=[0.1],
        )


def test_robot_action_rejects_strength_out_of_range() -> None:
    with pytest.raises(InterfaceValidationError, match="kick_strength"):
        RobotAction(
            action_id="action-0003",
            timestamp=0.0,
            action_type="KICK",
            kick_strength=1.5,
        )


def test_task_command_rejects_bad_target_position_length() -> None:
    with pytest.raises(InterfaceValidationError, match="target_position"):
        TaskCommand(
            command_id="cmd-0002",
            timestamp=0.0,
            command_type="KICK",
            target_position=[1.0, 2.0],
        )


def test_task_command_rejects_unknown_enum() -> None:
    with pytest.raises(InterfaceValidationError, match="command_type"):
        TaskCommand(
            command_id="cmd-0003",
            timestamp=0.0,
            command_type="BAD_COMMAND",
        )


def test_evaluation_log_rejects_missing_success_key() -> None:
    with pytest.raises(InterfaceValidationError, match="success missing keys"):
        EvaluationLog(
            **{
                **make_evaluation_log().to_dict(),
                "success": {
                    "contact_success": True,
                    "direction_success": True,
                },
            }
        )


def test_evaluation_log_rejects_bad_direction_error_range() -> None:
    with pytest.raises(InterfaceValidationError, match="direction_error_deg"):
        EvaluationLog(
            **{
                **make_evaluation_log().to_dict(),
                "direction_error_deg": 181.0,
            }
        )

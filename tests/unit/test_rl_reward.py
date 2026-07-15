"""Unit tests for RL kick reward shaping."""

from __future__ import annotations

from common.config_loader import load_config
from common.enums import KickState
from common.interfaces import WorldState
from project3_kick_control.rl.reward import KickRewardComputer

CONFIG_PATH = "project3_kick_control/configs/residual_kick.yaml"


def _world_state(**overrides) -> WorldState:
    payload = dict(
        timestamp=1.0,
        step_index=10,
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
    payload.update(overrides)
    return WorldState(**payload)


def test_contact_reward_given_once() -> None:
    config = load_config(CONFIG_PATH)
    computer = KickRewardComputer(config)
    state = _world_state()
    computer.reset(state)

    first = computer.compute(
        state=state,
        fsm_state=KickState.CONTACT,
        contact_happened=True,
        robot_fell=False,
        done=False,
    )
    second = computer.compute(
        state=state,
        fsm_state=KickState.CONTACT,
        contact_happened=True,
        robot_fell=False,
        done=False,
    )
    assert first.contact > 0.0
    assert second.contact == 0.0


def test_goal_reward_on_done() -> None:
    config = load_config(CONFIG_PATH)
    computer = KickRewardComputer(config)
    state = _world_state(ball_position=[3.2, 0.0, 0.11])
    computer.reset(state)

    breakdown = computer.compute(
        state=state,
        fsm_state=KickState.STABLE,
        contact_happened=True,
        robot_fell=False,
        done=True,
    )
    assert breakdown.goal > 0.0


def test_fall_penalty_reduces_total() -> None:
    config = load_config(CONFIG_PATH)
    computer = KickRewardComputer(config)
    state = _world_state()
    computer.reset(state)

    safe = computer.compute(
        state=state,
        fsm_state=KickState.RECOVER,
        contact_happened=False,
        robot_fell=False,
        done=False,
    )
    fallen = computer.compute(
        state=state,
        fsm_state=KickState.RECOVER,
        contact_happened=False,
        robot_fell=True,
        done=False,
    )
    assert fallen.total < safe.total

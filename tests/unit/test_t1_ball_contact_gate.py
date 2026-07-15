"""Unit tests for T1 foot-ball contact phase gating."""

from __future__ import annotations

import pytest

from project3_kick_control.environment.mujoco_env import (
    is_kick_foot_ball_collision,
    kick_phase_allows_t1_ball_boost,
)


def test_kick_phase_gate_accepts_forward_swing_and_contact() -> None:
    assert kick_phase_allows_t1_ball_boost("t1-kick-forward_swing")
    assert kick_phase_allows_t1_ball_boost("t1-kick-contact")


def test_kick_phase_gate_rejects_windup_phases() -> None:
    assert not kick_phase_allows_t1_ball_boost("t1-kick-shift_weight")
    assert not kick_phase_allows_t1_ball_boost("t1-kick-lift_leg")
    assert not kick_phase_allows_t1_ball_boost("t1-kick-back_swing")


def test_kick_foot_collision_requires_kick_foot() -> None:
    assert is_kick_foot_ball_collision("ball", "right_foot_link", kick_leg="right")
    assert not is_kick_foot_ball_collision("ball", "left_foot_link", kick_leg="right")
    assert not is_kick_foot_ball_collision("world", "ball", kick_leg="right")


def test_t1_ball_stays_anchored_before_forward_swing() -> None:
    import copy

    from common.config_loader import load_config
    from common.interfaces import TaskCommand
    from project3_kick_control.control.kick_aim import resolve_kick_direction_deg
    from project3_kick_control.control.kick_fsm import KickStateMachine
    from project3_kick_control.control.t1_kick_controller import T1KickController
    from project3_kick_control.environment.mujoco_env import MujocoKickEnvironment
    from project3_kick_control.evaluation.batch_runner import apply_trial_perturbation

    config = apply_trial_perturbation(
        load_config("project3_kick_control/configs/t1_chip_kick.yaml"),
        43,
    )
    config["simulation"]["t1_release_ball_on_forward_swing"] = False
    env = MujocoKickEnvironment()
    state = env.reset(config, 43)
    fsm = KickStateMachine(config)
    controller = T1KickController(config)
    controller.reset(state)
    command = TaskCommand(
        command_id="cmd-anchor",
        timestamp=0.0,
        command_type="KICK",
        kick_leg="right",
        kick_direction_deg=resolve_kick_direction_deg(config, seed=43),
        kick_strength=0.95,
        target_position=list(config["goal"]["center"]),
        timeout=10.0,
    )
    fsm.start(command)
    dt = float(config["simulation"]["timestep"])
    anchor = list(env._ball_anchor_pose or config["ball"]["initial_position"])

    for _ in range(1200):
        if not fsm.is_terminal():
            fsm.update(state, dt)
        action = controller.compute_action(
            fsm_state=fsm.state,
            phase_time=fsm.state_elapsed,
            world_state=state,
            command=command,
        )
        env.apply_action(action)
        state = env.step(dt)
        if not env.contact_happened:
            assert state.ball_velocity == [0.0, 0.0, 0.0]
            assert state.ball_position[0] == pytest.approx(anchor[0], abs=1e-4)
            assert state.ball_position[1] == pytest.approx(anchor[1], abs=1e-4)
            assert state.ball_position[2] == pytest.approx(anchor[2], abs=1e-4)
        if state.timestamp > 2.0:
            break

    assert env.contact_happened

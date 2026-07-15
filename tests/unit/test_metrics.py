"""Unit tests for stage-11 evaluation metrics."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from common.config_loader import load_config
from common.interfaces import TaskCommand
from project3_kick_control.environment.mock_env import MockKickEnvironment
from project3_kick_control.evaluation.evaluator import Evaluator
from project3_kick_control.evaluation.metrics import (
    ball_crossed_goal_mouth,
    ball_goal_crossing_height,
    direction_error_deg,
    effective_contact,
    first_contact_index,
    horizontal_distance,
    is_goal_scored,
    maximum_ball_speed,
    recovery_time,
    robot_fell,
    success_grades,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "default_kick.yaml"


def quat_from_roll_pitch(roll: float, pitch: float) -> list[float]:
    cr = math.cos(roll / 2.0)
    sr = math.sin(roll / 2.0)
    cp = math.cos(pitch / 2.0)
    sp = math.sin(pitch / 2.0)
    return [cr * cp, sr * cp, cr * sp, -sr * sp]


def make_history(config: dict):
    env = MockKickEnvironment()
    s0 = env.reset(config, seed=42)
    s1 = env.get_state()
    s1.timestamp = 0.5
    s1.ball_velocity = [2.0, 0.0, 0.0]
    s1.ball_position = [1.0, -0.08, 0.11]
    s2 = env.get_state()
    s2.timestamp = 1.6
    s2.ball_velocity = [0.2, 0.0, 0.0]
    s2.ball_position = [3.1, 0.0, 0.11]
    return [s0, s1, s2]


def make_command(config: dict) -> TaskCommand:
    return TaskCommand(
        command_id="cmd-eval-test",
        timestamp=0.0,
        command_type="KICK",
        kick_leg=config["kick"]["leg"],
        kick_direction_deg=config["kick"]["direction_deg"],
        kick_strength=config["kick"]["strength"],
        target_position=config["goal"]["center"],
        timeout=config["simulation"]["max_duration"],
    )


def test_horizontal_distance() -> None:
    assert horizontal_distance([0.0, 0.0, 5.0], [3.0, 4.0, 1.0]) == pytest.approx(5.0)


def test_maximum_ball_speed_and_contact_index() -> None:
    config = load_config(DEFAULT_CONFIG)
    history = make_history(config)

    assert first_contact_index(history, 0.1) == 1
    assert maximum_ball_speed(history) == pytest.approx(2.0)


def test_direction_error_is_small_toward_goal() -> None:
    config = load_config(DEFAULT_CONFIG)
    history = make_history(config)

    assert direction_error_deg(history) < 5.0


def test_direction_error_is_180_without_motion() -> None:
    config = load_config(DEFAULT_CONFIG)
    env = MockKickEnvironment()
    state = env.reset(config, seed=42)

    assert direction_error_deg([state]) == 180.0


def test_goal_scored_true_inside_goal() -> None:
    config = load_config(DEFAULT_CONFIG)
    final = make_history(config)[-1]

    assert is_goal_scored(final) is True


def test_ball_crossed_goal_mouth_when_passing_through() -> None:
    config = load_config(DEFAULT_CONFIG)
    history = make_history(config)

    assert ball_crossed_goal_mouth(history) is True
    cross_z = ball_goal_crossing_height(history)
    assert cross_z is not None
    assert 0.0 <= cross_z <= float(history[0].goal_height)


def test_ball_crossed_goal_mouth_false_when_missing_goal_plane() -> None:
    config = load_config(DEFAULT_CONFIG)
    env = MockKickEnvironment()
    start = env.reset(config, seed=42)
    wide = env.get_state()
    wide.timestamp = 1.0
    wide.ball_position = [3.2, 2.0, 0.11]
    wide.ball_velocity = [2.0, 0.0, 0.0]
    prev = env.get_state()
    prev.timestamp = 0.5
    prev.ball_position = [1.0, 2.0, 0.11]
    prev.ball_velocity = [2.0, 0.0, 0.0]

    assert ball_crossed_goal_mouth([start, prev, wide]) is False


def test_evaluator_scores_crossing_not_only_final_position() -> None:
    config = load_config(DEFAULT_CONFIG)
    env = MockKickEnvironment()
    start = env.reset(config, seed=42)
    before = env.get_state()
    before.timestamp = 0.5
    before.ball_position = [1.0, 0.0, 0.11]
    before.ball_velocity = [2.0, 0.0, 0.0]
    through = env.get_state()
    through.timestamp = 0.9
    through.ball_position = [3.05, 0.0, 0.11]
    through.ball_velocity = [2.0, 0.0, 0.0]
    after_wide = env.get_state()
    after_wide.timestamp = 1.6
    after_wide.ball_position = [5.0, 2.0, 0.11]
    after_wide.ball_velocity = [0.2, 0.0, 0.0]
    history = [start, before, through, after_wide]
    evaluator = Evaluator(config, DEFAULT_CONFIG)

    log = evaluator.evaluate(
        history=history,
        command=make_command(config),
        seed=42,
        execution_time=0.01,
        experiment_id="cross-test",
    )

    assert is_goal_scored(after_wide) is False
    assert log.scored is True
    assert log.success["goal_success"] is True


def test_robot_fell_from_low_torso() -> None:
    config = load_config(DEFAULT_CONFIG)
    state = make_history(config)[0]
    state.torso_position[2] = 0.2

    assert robot_fell(state, config["evaluation"]) is True


def test_robot_fell_from_large_roll() -> None:
    config = load_config(DEFAULT_CONFIG)
    state = make_history(config)[0]
    state.torso_orientation = quat_from_roll_pitch(math.radians(45.0), 0.0)

    assert robot_fell(state, config["evaluation"]) is True


def test_recovery_time_after_contact() -> None:
    config = load_config(DEFAULT_CONFIG)
    history = make_history(config)

    assert recovery_time(history, 1, config["evaluation"]) == pytest.approx(1.1)


def test_effective_contact_and_success_grades() -> None:
    config = load_config(DEFAULT_CONFIG)

    assert effective_contact(1.0, 1.0, config) is True
    grades = success_grades(
        contact_success=True,
        direction_error=1.0,
        scored=True,
        fell=False,
        recovery=1.0,
        exception_type="",
        config=config,
    )

    assert grades.contact_success is True
    assert grades.direction_success is True
    assert grades.goal_success is True
    assert grades.stability_success is True
    assert grades.overall_success is True


def test_evaluator_outputs_evaluation_log() -> None:
    config = load_config(DEFAULT_CONFIG)
    history = make_history(config)
    evaluator = Evaluator(config, DEFAULT_CONFIG)

    log = evaluator.evaluate(
        history=history,
        command=make_command(config),
        seed=42,
        execution_time=0.01,
        experiment_id="eval-test",
        fsm_history=[{"time": 0.0, "state": "CONTACT"}],
    )

    assert log.experiment_id == "eval-test"
    assert log.effective_contact is True
    assert log.scored is True
    assert log.success["overall_success"] is True
    assert any(item.get("type") == "fsm" for item in log.state_history)

"""Unit tests for goal-mouth random kick aim."""

from __future__ import annotations

import math

import pytest

from project3_kick_control.control.kick_aim import (
    ball_world_position_from_spawn,
    configure_t1_spawn_facing_goal,
    direction_deg_from_xy,
    resolve_kick_direction_deg,
    sample_goal_mouth_direction_deg,
    yaw_quaternion_wxyz,
)


def _field_like_config() -> dict:
    return {
        "experiment": {"seed": 42},
        "ball": {"initial_position": [0.20, -0.08, 0.055]},
        "goal": {"center": [7.0, 0.0, 0.0], "width": 2.6, "height": 1.8},
        "kick": {
            "direction_deg": 0.0,
            "random_aim_in_goal": True,
            "goal_aim_margin": 0.12,
        },
    }


def test_random_aim_disabled_returns_base_direction() -> None:
    config = _field_like_config()
    config["kick"]["random_aim_in_goal"] = False
    assert resolve_kick_direction_deg(config, seed=99) == 0.0


def test_random_aim_within_goal_mouth_angle_range() -> None:
    import random

    config = _field_like_config()
    rng = random.Random(42)
    direction = sample_goal_mouth_direction_deg(config, rng)

    half_w = 2.6 / 2.0 - 0.12
    bx, by = 0.20, -0.08
    min_deg = math.degrees(math.atan2(-half_w - by, 7.0 - bx))
    max_deg = math.degrees(math.atan2(half_w - by, 7.0 - bx))
    assert min_deg <= direction <= max_deg


def test_resolve_is_reproducible_with_seed() -> None:
    config = _field_like_config()
    a = resolve_kick_direction_deg(config, seed=123)
    b = resolve_kick_direction_deg(config, seed=123)
    c = resolve_kick_direction_deg(config, seed=124)
    assert a == b
    assert a != c


def test_direction_deg_from_xy_points_at_goal_center() -> None:
    direction = direction_deg_from_xy((4.3, -0.9), (7.0, 0.0))
    assert direction == pytest.approx(math.degrees(math.atan2(0.9, 2.7)), abs=1e-6)


def test_configure_t1_spawn_facing_goal_aligns_yaw_and_ball() -> None:
    config = {
        "goal": {"center": [7.0, 0.0, 0.0], "width": 2.6},
        "ball": {"radius": 0.05},
        "kick": {"direction_deg": 0.0, "random_aim_in_goal": False},
        "robot": {
            "face_goal": True,
            "spawn_position": [4.30, -0.90, 0.0],
            "ball_offset": [0.28, -0.08],
        },
    }
    updated = configure_t1_spawn_facing_goal(config, seed=1)
    stand_yaw = direction_deg_from_xy((4.30, -0.90), (7.0, 0.0))
    first_ball = ball_world_position_from_spawn(
        [4.30, -0.90, 0.0],
        ball_offset=[0.28, -0.08],
        yaw_rad=math.radians(stand_yaw),
        ball_z=0.05,
    )
    expected_dir = direction_deg_from_xy((first_ball[0], first_ball[1]), (7.0, 0.0))
    assert updated["kick"]["direction_deg"] == pytest.approx(expected_dir, abs=1e-6)
    expected_ball = ball_world_position_from_spawn(
        [4.30, -0.90, 0.0],
        ball_offset=[0.28, -0.08],
        yaw_rad=math.radians(expected_dir),
        ball_z=0.05,
    )
    assert updated["ball"]["initial_position"] == pytest.approx(expected_ball, abs=1e-6)


def test_yaw_quaternion_wxyz_is_unit_length() -> None:
    quat = yaw_quaternion_wxyz(math.radians(18.0))
    norm = math.sqrt(sum(component * component for component in quat))
    assert norm == pytest.approx(1.0, abs=1e-9)


def test_is_flat_kick_enhanced_requires_flag() -> None:
    from project3_kick_control.control.kick_aim import is_flat_kick_enhanced

    assert not is_flat_kick_enhanced({"kick": {}})
    assert is_flat_kick_enhanced({"kick": {"flat": {"enabled": True}}})

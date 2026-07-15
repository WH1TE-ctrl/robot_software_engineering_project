"""Kick aim helpers: random direction toward a point inside the goal mouth."""

from __future__ import annotations

import math
import random
from typing import Any


def is_chip_kick(config: dict[str, Any]) -> bool:
    """Return whether the kick config requests a chip / high loft shot."""

    kick = config.get("kick", {})
    if str(kick.get("mode", "flat")).lower() == "chip":
        return True
    chip = kick.get("chip", {})
    return isinstance(chip, dict) and bool(chip.get("enabled", False))


def flat_params(config: dict[str, Any]) -> dict[str, float]:
    """Return flat-kick whole-body tuning (only when flat enhancement is enabled)."""

    flat = config.get("kick", {}).get("flat", {})
    if not isinstance(flat, dict):
        flat = {}
    return {
        "support_hip_roll_deg": float(flat.get("support_hip_roll_deg", 4.0)),
        "support_knee_extra_deg": float(flat.get("support_knee_extra_deg", 4.0)),
        "support_ankle_roll_deg": float(flat.get("support_ankle_roll_deg", 2.5)),
        "waist_lean_deg": float(flat.get("waist_lean_deg", 2.5)),
        "arm_swing_deg": float(flat.get("arm_swing_deg", 18.0)),
        "kick_leg_back_deg": float(flat.get("kick_leg_back_deg", 8.0)),
        "contact_foot_pitch_deg": float(flat.get("contact_foot_pitch_deg", 10.0)),
        "back_swing_knee_extra_deg": float(flat.get("back_swing_knee_extra_deg", 10.0)),
    }


def is_flat_kick_enhanced(config: dict[str, Any]) -> bool:
    """Return whether flat-kick whole-body pose enhancement is requested."""

    flat = config.get("kick", {}).get("flat", {})
    return isinstance(flat, dict) and bool(flat.get("enabled", False))


def chip_params(config: dict[str, Any]) -> dict[str, float]:
    """Return chip tuning with safe defaults (only used when chip mode is on)."""

    chip = config.get("kick", {}).get("chip", {})
    if not isinstance(chip, dict):
        chip = {}
    return {
        "target_loft_deg": float(chip.get("target_loft_deg", 35.0)),
        "contact_foot_pitch_deg": float(chip.get("contact_foot_pitch_deg", -25.0)),
        "follow_through_height": float(chip.get("follow_through_height", 0.15)),
        "post_contact_z_boost": float(chip.get("post_contact_z_boost", 1.2)),
        # T1 触球附加冲量倍率（平踢默认等价 1.0；高踢演示可调大）
        "impulse_scale": float(chip.get("impulse_scale", 1.0)),
        # 压低水平分量、抬高抛物线，侧视更易看出挑射弧度
        "horizontal_impulse_scale": float(chip.get("horizontal_impulse_scale", 1.0)),
        # 全身 chip 姿态（度 / 米），仅 T1 目标生成使用
        "support_hip_roll_deg": float(chip.get("support_hip_roll_deg", 5.0)),
        "support_knee_extra_deg": float(chip.get("support_knee_extra_deg", 6.0)),
        "support_ankle_roll_deg": float(chip.get("support_ankle_roll_deg", 3.5)),
        "waist_lean_deg": float(chip.get("waist_lean_deg", 4.0)),
        "arm_swing_deg": float(chip.get("arm_swing_deg", 28.0)),
        "lift_hip_extra_deg": float(chip.get("lift_hip_extra_deg", 16.0)),
        "lift_knee_extra_deg": float(chip.get("lift_knee_extra_deg", 20.0)),
        "lift_toe_down_deg": float(chip.get("lift_toe_down_deg", 18.0)),
        "back_swing_knee_extra_deg": float(chip.get("back_swing_knee_extra_deg", 30.0)),
    }


def direction_deg_from_xy(origin_xy: tuple[float, float], target_xy: tuple[float, float]) -> float:
    """Return world-frame kick direction (deg) from origin to target."""

    dx = float(target_xy[0]) - float(origin_xy[0])
    dy = float(target_xy[1]) - float(origin_xy[1])
    if abs(dx) <= 1e-6 and abs(dy) <= 1e-6:
        return 0.0
    return math.degrees(math.atan2(dy, dx))


def ball_world_position_from_spawn(
    spawn_xyz: list[float],
    *,
    ball_offset: list[float],
    yaw_rad: float,
    ball_z: float,
) -> list[float]:
    """Map robot-frame ball offset (forward, lateral) to world coordinates.

    Lateral < 0 places the ball on the robot's right (right-foot chip).
    """

    forward = float(ball_offset[0])
    lateral = float(ball_offset[1])
    sx = float(spawn_xyz[0])
    sy = float(spawn_xyz[1])
    cos_y = math.cos(yaw_rad)
    sin_y = math.sin(yaw_rad)
    ball_x = sx + forward * cos_y - lateral * sin_y
    ball_y = sy + forward * sin_y + lateral * cos_y
    return [ball_x, ball_y, float(ball_z)]


def yaw_quaternion_wxyz(yaw_rad: float) -> list[float]:
    """Build a MuJoCo base quaternion `[w, x, y, z]` for a z-axis yaw."""

    half = 0.5 * float(yaw_rad)
    return [math.cos(half), 0.0, 0.0, math.sin(half)]


def kick_origin_xy(config: dict[str, Any]) -> tuple[float, float]:
    """Return the planar origin used for aim (spawn position when available)."""

    spawn = config.get("robot", {}).get("spawn_position")
    if isinstance(spawn, (list, tuple)) and len(spawn) >= 2:
        return float(spawn[0]), float(spawn[1])
    ball = config.get("ball", {}).get("initial_position", [0.0, 0.0, 0.0])
    return float(ball[0]), float(ball[1])


def configure_t1_spawn_facing_goal(config: dict[str, Any], *, seed: int | None = None) -> dict[str, Any]:
    """Align spawn yaw, kick direction, and ball placement toward the goal."""

    robot = config.get("robot", {})
    if not robot.get("face_goal"):
        return config

    spawn = robot.get("spawn_position")
    if not isinstance(spawn, (list, tuple)) or len(spawn) < 3:
        return config

    kick = config.setdefault("kick", {})
    goal = config.get("goal", {})
    goal_center = goal.get("center", [7.0, 0.0, 0.0])
    gx = float(goal_center[0])
    gy = float(goal_center[1])

    origin = kick_origin_xy(config)
    stand_yaw_deg = direction_deg_from_xy(origin, (gx, gy))
    ball_offset = robot.get("ball_offset", [0.28, -0.08])
    ball_z = float(config.get("ball", {}).get("radius", 0.05))
    spawn_xyz = [float(spawn[0]), float(spawn[1]), float(spawn[2])]

    config["ball"]["initial_position"] = ball_world_position_from_spawn(
        spawn_xyz,
        ball_offset=[float(ball_offset[0]), float(ball_offset[1])],
        yaw_rad=math.radians(stand_yaw_deg),
        ball_z=ball_z,
    )
    ball_xy = (
        float(config["ball"]["initial_position"][0]),
        float(config["ball"]["initial_position"][1]),
    )

    if kick.get("random_aim_in_goal"):
        trial_seed = int(seed if seed is not None else config.get("experiment", {}).get("seed", 0))
        direction_deg = sample_goal_mouth_direction_deg(
            config,
            random.Random(trial_seed),
            origin_xy=ball_xy,
        )
    else:
        direction_deg = direction_deg_from_xy(ball_xy, (gx, gy))

    kick_yaw_rad = math.radians(direction_deg)
    config["kick"]["direction_deg"] = float(direction_deg)
    config["ball"]["initial_position"] = ball_world_position_from_spawn(
        spawn_xyz,
        ball_offset=[float(ball_offset[0]), float(ball_offset[1])],
        yaw_rad=kick_yaw_rad,
        ball_z=ball_z,
    )
    return config


def sample_goal_mouth_direction_deg(
    config: dict[str, Any],
    rng: random.Random,
    *,
    origin_xy: tuple[float, float] | None = None,
) -> float:
    """Sample a kick direction (degrees) toward a random y inside the goal width."""

    goal = config.get("goal", {})
    kick = config.get("kick", {})

    if origin_xy is None:
        bx, by = kick_origin_xy(config)
    else:
        bx, by = float(origin_xy[0]), float(origin_xy[1])
    gx = float(goal.get("center", [3.0, 0.0, 0.0])[0])
    gy = float(goal.get("center", [3.0, 0.0, 0.0])[1])
    half_width = float(goal.get("width", 2.6)) / 2.0
    margin = float(kick.get("goal_aim_margin", 0.12))

    usable_half = max(half_width - margin, margin)
    target_y = rng.uniform(gy - usable_half, gy + usable_half)

    dx = gx - bx
    dy = target_y - by
    if dx <= 1e-6:
        return float(kick.get("direction_deg", 0.0))
    return math.degrees(math.atan2(dy, dx))


def resolve_kick_direction_deg(config: dict[str, Any], *, seed: int | None = None) -> float:
    """Return kick direction; optionally randomize aim inside the goal mouth."""

    kick = config.get("kick", {})
    base = float(kick.get("direction_deg", 0.0))
    if not kick.get("random_aim_in_goal"):
        return base

    trial_seed = int(seed if seed is not None else config.get("experiment", {}).get("seed", 0))
    return sample_goal_mouth_direction_deg(config, random.Random(trial_seed))

"""Evaluation metrics for flat-kick and chip-kick experiments."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from common.interfaces import WorldState


@dataclass(frozen=True)
class SuccessGrades:
    """Structured success indicators for one kick trial."""

    contact_success: bool
    direction_success: bool
    goal_success: bool
    stability_success: bool
    overall_success: bool
    chip_success: bool = True

    def to_dict(self) -> dict[str, bool]:
        """Return JSON-ready success flags."""

        return {
            "contact_success": self.contact_success,
            "direction_success": self.direction_success,
            "goal_success": self.goal_success,
            "stability_success": self.stability_success,
            "overall_success": self.overall_success,
            "chip_success": self.chip_success,
        }


def horizontal_distance(initial_position: list[float], final_position: list[float]) -> float:
    """Compute horizontal distance between two 3D positions."""

    return math.hypot(final_position[0] - initial_position[0], final_position[1] - initial_position[1])


def maximum_ball_speed(history: list[WorldState], *, start_index: int = 0) -> float:
    """Compute maximum 3D ball speed after `start_index`."""

    return max(
        (math.sqrt(sum(component * component for component in state.ball_velocity)) for state in history[start_index:]),
        default=0.0,
    )


def maximum_ball_z_speed(history: list[WorldState], *, start_index: int = 0) -> float:
    """Compute maximum upward ball z-velocity after `start_index`."""

    return max((float(state.ball_velocity[2]) for state in history[start_index:]), default=0.0)


def ball_peak_height(history: list[WorldState], *, start_index: int = 0) -> float:
    """Compute peak ball height (world z) after `start_index`."""

    return max((float(state.ball_position[2]) for state in history[start_index:]), default=0.0)


def first_contact_index(history: list[WorldState], minimum_contact_speed: float) -> int | None:
    """Estimate first effective contact index from ball speed threshold."""

    for index, state in enumerate(history):
        speed = math.sqrt(sum(component * component for component in state.ball_velocity))
        if speed >= minimum_contact_speed:
            return index
    return None


def direction_error_deg(history: list[WorldState]) -> float:
    """Compute angle between strongest horizontal ball velocity and goal direction."""

    if not history:
        return 180.0
    best_state = max(history, key=lambda state: math.hypot(state.ball_velocity[0], state.ball_velocity[1]))
    vx, vy = best_state.ball_velocity[0], best_state.ball_velocity[1]
    speed_xy = math.hypot(vx, vy)
    if speed_xy <= 1e-9:
        return 180.0

    initial = history[0]
    goal_dx = initial.goal_position[0] - initial.ball_position[0]
    goal_dy = initial.goal_position[1] - initial.ball_position[1]
    goal_norm = math.hypot(goal_dx, goal_dy)
    if goal_norm <= 1e-9:
        return 180.0

    dot = (vx * goal_dx + vy * goal_dy) / (speed_xy * goal_norm)
    dot = max(-1.0, min(1.0, dot))
    return math.degrees(math.acos(dot))


def ball_position_in_goal_mouth(x: float, y: float, z: float, state: WorldState) -> bool:
    """Return whether a world position lies inside the goal mouth on/behind the goal line."""

    goal_x = float(state.goal_position[0])
    goal_y = float(state.goal_position[1])
    half_width = float(state.goal_width) / 2.0
    return (
        x >= goal_x
        and goal_y - half_width <= y <= goal_y + half_width
        and 0.0 <= z <= float(state.goal_height)
    )


def ball_goal_crossing_height(history: list[WorldState]) -> float | None:
    """Return ball height (z) when it crosses the goal line inside the mouth, if any."""

    if not history or len(history) < 2:
        return None
    for prev, curr in zip(history[:-1], history[1:]):
        goal_x = float(prev.goal_position[0])
        px, py, pz = (float(prev.ball_position[0]), float(prev.ball_position[1]), float(prev.ball_position[2]))
        cx, cy, cz = (float(curr.ball_position[0]), float(curr.ball_position[1]), float(curr.ball_position[2]))
        if px < goal_x <= cx:
            if abs(cx - px) <= 1e-9:
                cross_y, cross_z = cy, cz
            else:
                alpha = (goal_x - px) / (cx - px)
                cross_y = py + alpha * (cy - py)
                cross_z = pz + alpha * (cz - pz)
            if ball_position_in_goal_mouth(goal_x, cross_y, cross_z, prev):
                return float(cross_z)
    return None


def ball_crossed_goal_mouth(history: list[WorldState]) -> bool:
    """Return whether the ball passed through the goal mouth while crossing the goal line."""

    if not history:
        return False
    if len(history) == 1:
        pos = history[0].ball_position
        return ball_position_in_goal_mouth(pos[0], pos[1], pos[2], history[0])

    for prev, curr in zip(history[:-1], history[1:]):
        goal_x = float(prev.goal_position[0])
        px, py, pz = (float(prev.ball_position[0]), float(prev.ball_position[1]), float(prev.ball_position[2]))
        cx, cy, cz = (float(curr.ball_position[0]), float(curr.ball_position[1]), float(curr.ball_position[2]))

        if px < goal_x <= cx:
            if abs(cx - px) <= 1e-9:
                cross_y, cross_z = cy, cz
            else:
                alpha = (goal_x - px) / (cx - px)
                cross_y = py + alpha * (cy - py)
                cross_z = pz + alpha * (cz - pz)
            if ball_position_in_goal_mouth(goal_x, cross_y, cross_z, prev):
                return True
    return False


def is_goal_scored(final_state: WorldState) -> bool:
    """Return whether the ball is inside the goal mouth at the sampled state."""

    pos = final_state.ball_position
    return ball_position_in_goal_mouth(pos[0], pos[1], pos[2], final_state)


def robot_fell(state: WorldState, evaluation_config: dict[str, Any]) -> bool:
    """Detect a fall from torso height and roll/pitch thresholds."""

    if state.torso_position[2] < float(evaluation_config["torso_min_height"]):
        return True
    roll, pitch = _roll_pitch_from_quaternion(state.torso_orientation)
    return (
        abs(math.degrees(roll)) > float(evaluation_config["maximum_roll_deg"])
        or abs(math.degrees(pitch)) > float(evaluation_config["maximum_pitch_deg"])
    )


def recovery_time(history: list[WorldState], contact_index: int | None, evaluation_config: dict[str, Any]) -> float | None:
    """Compute time from contact to continuous stable posture."""

    if contact_index is None or not history:
        return None
    stable_required = float(evaluation_config["stable_duration"])
    stable_start: float | None = None
    contact_time = history[contact_index].timestamp
    for state in history[contact_index:]:
        if _is_stable(state, evaluation_config):
            if stable_start is None:
                stable_start = state.timestamp
            if state.timestamp - stable_start >= stable_required:
                return state.timestamp - contact_time
        else:
            stable_start = None
    return None


def effective_contact(max_speed: float, ball_distance: float, config: dict[str, Any]) -> bool:
    """Return whether the trial satisfies minimum speed and distance criteria."""

    return (
        max_speed >= float(config["ball"]["minimum_contact_speed"])
        and ball_distance >= float(config["evaluation"]["minimum_ball_distance"])
    )


def chip_loft_success(
    *,
    max_z_speed: float,
    peak_height: float,
    fell_within_window: bool,
    config: dict[str, Any],
) -> bool:
    """Return whether chip loft thresholds (if configured) are satisfied."""

    evaluation = config.get("evaluation", {})
    has_loft_gate = "minimum_ball_z_speed" in evaluation or "minimum_peak_height" in evaluation
    if not has_loft_gate:
        return True
    ok = True
    if "minimum_ball_z_speed" in evaluation:
        ok = ok and max_z_speed >= float(evaluation["minimum_ball_z_speed"])
    if "minimum_peak_height" in evaluation:
        ok = ok and peak_height >= float(evaluation["minimum_peak_height"])
    if "post_contact_no_fall_sec" in evaluation:
        ok = ok and not fell_within_window
    return ok


def fell_within_post_contact_window(
    history: list[WorldState],
    contact_index: int | None,
    evaluation_config: dict[str, Any],
) -> bool:
    """Return True if the robot fell within the configured post-contact window."""

    if contact_index is None or not history:
        return False
    window = float(evaluation_config.get("post_contact_no_fall_sec", 0.0))
    if window <= 0.0:
        return any(robot_fell(state, evaluation_config) for state in history[contact_index:])
    contact_time = history[contact_index].timestamp
    for state in history[contact_index:]:
        if state.timestamp - contact_time > window:
            break
        if robot_fell(state, evaluation_config):
            return True
    return False


def success_grades(
    *,
    contact_success: bool,
    direction_error: float,
    scored: bool,
    fell: bool,
    recovery: float | None,
    exception_type: str,
    config: dict[str, Any],
    chip_success: bool = True,
) -> SuccessGrades:
    """Compute success grades for flat and chip kicks."""

    direction_success = contact_success and direction_error <= float(config["evaluation"]["direction_tolerance_deg"])
    stability_success = not fell and recovery is not None
    overall_success = contact_success and direction_success and chip_success and not exception_type
    return SuccessGrades(
        contact_success,
        direction_success,
        scored,
        stability_success,
        overall_success,
        chip_success,
    )


def _is_stable(state: WorldState, evaluation_config: dict[str, Any]) -> bool:
    roll, pitch = _roll_pitch_from_quaternion(state.torso_orientation)
    angular_speed = math.sqrt(sum(component * component for component in state.torso_angular_velocity))
    return (
        abs(math.degrees(roll)) <= float(evaluation_config["stable_roll_deg"])
        and abs(math.degrees(pitch)) <= float(evaluation_config["stable_pitch_deg"])
        and angular_speed <= float(evaluation_config["stable_angular_velocity"])
        and state.left_foot_contact
    )


def _roll_pitch_from_quaternion(quaternion_wxyz: list[float]) -> tuple[float, float]:
    w, x, y, z = (float(value) for value in quaternion_wxyz)
    norm = math.sqrt(w * w + x * x + y * y + z * z)
    if norm <= 0.0 or not math.isfinite(norm):
        return math.pi, math.pi
    w, x, y, z = w / norm, x / norm, y / norm, z / norm
    roll = math.atan2(2.0 * (w * x + y * z), 1.0 - 2.0 * (x * x + y * y))
    sinp = 2.0 * (w * y - z * x)
    pitch = math.copysign(math.pi / 2.0, sinp) if abs(sinp) >= 1.0 else math.asin(sinp)
    return roll, pitch

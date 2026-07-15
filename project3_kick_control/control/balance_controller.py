"""Simple torso attitude feedback for kick balance assistance."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from common.exceptions import ControlError
from common.interfaces import WorldState


@dataclass(frozen=True)
class BalanceCorrection:
    """Limited balance correction terms for the support side."""

    support_hip_roll_correction: float
    support_ankle_roll_correction: float
    support_ankle_pitch_correction: float
    torso_pitch_correction: float
    enabled: bool
    support_contact_lost: bool
    severe_deviation: bool
    failure_reason: str = ""


class BalanceController:
    """Compute small posture corrections from torso roll and pitch.

    This controller is intentionally simple for the base project. It does not
    implement ZMP, MPC, or whole-body dynamics; it only adds bounded feedback
    terms that should not replace the original kick trajectory.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config

    def compute_correction(
        self,
        state: WorldState,
        *,
        support_leg: str,
        phase: str,
    ) -> BalanceCorrection:
        """Compute limited roll/pitch feedback corrections."""

        balance = self.config["balance"]
        evaluation = self.config["evaluation"]
        enabled_phases = set(balance.get("enabled_phases", []))
        enabled = bool(balance["enabled"]) and (not enabled_phases or phase in enabled_phases)
        support_contact_lost = not self._support_contact_ok(state, support_leg)

        roll, pitch = quaternion_to_roll_pitch(state.torso_orientation)
        roll_rate = float(state.torso_angular_velocity[0])
        pitch_rate = float(state.torso_angular_velocity[1])

        severe_reason = self._severe_deviation_reason(roll, pitch, evaluation)
        if not enabled:
            return BalanceCorrection(0.0, 0.0, 0.0, 0.0, False, support_contact_lost, False)

        if support_contact_lost:
            return BalanceCorrection(
                0.0,
                0.0,
                0.0,
                0.0,
                True,
                True,
                False,
                f"{support_leg}_support_contact_lost",
            )

        if severe_reason:
            return BalanceCorrection(0.0, 0.0, 0.0, 0.0, True, False, True, severe_reason)

        max_correction = float(balance["maximum_correction"])
        roll_feedback = -(float(balance["roll_kp"]) * roll + float(balance["roll_kd"]) * roll_rate)
        pitch_feedback = -(
            float(balance["pitch_kp"]) * pitch + float(balance["pitch_kd"]) * pitch_rate
        )

        support_hip_roll = _clip(roll_feedback, max_correction)
        support_ankle_roll = _clip(0.5 * roll_feedback, max_correction)
        support_ankle_pitch = _clip(0.5 * pitch_feedback, max_correction)
        torso_pitch = _clip(pitch_feedback, max_correction)

        return BalanceCorrection(
            support_hip_roll_correction=support_hip_roll,
            support_ankle_roll_correction=support_ankle_roll,
            support_ankle_pitch_correction=support_ankle_pitch,
            torso_pitch_correction=torso_pitch,
            enabled=True,
            support_contact_lost=False,
            severe_deviation=False,
        )

    def _support_contact_ok(self, state: WorldState, support_leg: str) -> bool:
        if support_leg == "left":
            return state.left_foot_contact
        if support_leg == "right":
            return state.right_foot_contact
        raise ControlError(f"support_leg must be 'left' or 'right', got {support_leg!r}")

    def _severe_deviation_reason(
        self, roll_rad: float, pitch_rad: float, evaluation: dict[str, Any]
    ) -> str:
        roll_deg = abs(math.degrees(roll_rad))
        pitch_deg = abs(math.degrees(pitch_rad))
        if roll_deg > float(evaluation["maximum_roll_deg"]):
            return "torso_roll_exceeds_limit"
        if pitch_deg > float(evaluation["maximum_pitch_deg"]):
            return "torso_pitch_exceeds_limit"
        return ""


def quaternion_to_roll_pitch(quaternion_wxyz: list[float]) -> tuple[float, float]:
    """Convert a `[w, x, y, z]` quaternion to roll and pitch in radians."""

    if len(quaternion_wxyz) != 4:
        raise ControlError("torso_orientation quaternion must have length 4")
    w, x, y, z = (float(value) for value in quaternion_wxyz)
    norm = math.sqrt(w * w + x * x + y * y + z * z)
    if norm <= 0.0 or not math.isfinite(norm):
        raise ControlError("torso_orientation quaternion norm must be finite and positive")
    w, x, y, z = w / norm, x / norm, y / norm, z / norm

    sinr_cosp = 2.0 * (w * x + y * z)
    cosr_cosp = 1.0 - 2.0 * (x * x + y * y)
    roll = math.atan2(sinr_cosp, cosr_cosp)

    sinp = 2.0 * (w * y - z * x)
    if abs(sinp) >= 1.0:
        pitch = math.copysign(math.pi / 2.0, sinp)
    else:
        pitch = math.asin(sinp)
    return roll, pitch


def _clip(value: float, limit: float) -> float:
    return max(-limit, min(limit, value))

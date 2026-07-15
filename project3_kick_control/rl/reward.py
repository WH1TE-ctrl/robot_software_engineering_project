"""Reward computation for residual kick reinforcement learning."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from common.enums import KickState
from common.interfaces import WorldState
from project3_kick_control.control.balance_controller import quaternion_to_roll_pitch


@dataclass(frozen=True)
class RewardBreakdown:
    """Per-step reward components for logging and tests."""

    total: float
    alive: float
    ball_progress: float
    ball_speed: float
    direction: float
    stability: float
    contact: float
    goal: float
    fall_penalty: float


class KickRewardComputer:
    """Shape rewards for CR-001/002/003/006 without replacing the rule baseline."""

    ACTIVE_PHASES: tuple[str, ...] = (
        "PREPARE",
        "SHIFT_WEIGHT",
        "LIFT_LEG",
        "BACK_SWING",
        "FORWARD_SWING",
        "CONTACT",
        "RETRACT",
        "RECOVER",
    )

    def __init__(self, config: dict[str, Any]) -> None:
        rl_cfg = config.get("rl", {})
        self.weights = {
            "alive": float(rl_cfg.get("reward_alive", 0.01)),
            "ball_progress": float(rl_cfg.get("reward_ball_progress", 0.8)),
            "ball_speed": float(rl_cfg.get("reward_ball_speed", 0.05)),
            "direction": float(rl_cfg.get("reward_direction", 0.4)),
            "stability": float(rl_cfg.get("reward_stability", 0.3)),
            "contact": float(rl_cfg.get("reward_contact", 1.0)),
            "goal": float(rl_cfg.get("reward_goal", 5.0)),
            "fall_penalty": float(rl_cfg.get("penalty_fall", 3.0)),
        }
        self.goal_direction_deg = float(config.get("kick", {}).get("direction_deg", 0.0))
        self.minimum_ball_distance = float(config.get("evaluation", {}).get("minimum_ball_distance", 0.5))
        self._initial_ball_xy: np.ndarray | None = None
        self._contact_reward_given = False

    def reset(self, state: WorldState) -> None:
        self._initial_ball_xy = np.array(state.ball_position[:2], dtype=np.float64)
        self._contact_reward_given = False

    def compute(
        self,
        *,
        state: WorldState,
        fsm_state: KickState,
        contact_happened: bool,
        robot_fell: bool,
        done: bool,
    ) -> RewardBreakdown:
        if self._initial_ball_xy is None:
            self.reset(state)

        alive = self.weights["alive"]
        ball_progress = self._ball_progress_reward(state)
        ball_speed = self._ball_speed_reward(state, contact_happened)
        direction = self._direction_reward(state, contact_happened)
        stability = self._stability_reward(state, fsm_state)
        contact = self._contact_reward(contact_happened)
        goal = self._goal_reward(state, done)
        fall_penalty = self.weights["fall_penalty"] if robot_fell else 0.0

        total = alive + ball_progress + ball_speed + direction + stability + contact + goal - fall_penalty
        return RewardBreakdown(
            total=float(total),
            alive=alive,
            ball_progress=ball_progress,
            ball_speed=ball_speed,
            direction=direction,
            stability=stability,
            contact=contact,
            goal=goal,
            fall_penalty=fall_penalty,
        )

    def _ball_progress_reward(self, state: WorldState) -> float:
        assert self._initial_ball_xy is not None
        current = np.array(state.ball_position[:2], dtype=np.float64)
        progress = float(current[0] - self._initial_ball_xy[0])
        if progress <= 0.0:
            return 0.0
        return self.weights["ball_progress"] * min(progress / max(self.minimum_ball_distance, 1e-6), 1.0)

    def _ball_speed_reward(self, state: WorldState, contact_happened: bool) -> float:
        if not contact_happened:
            return 0.0
        speed = float(np.linalg.norm(state.ball_velocity[:2]))
        return self.weights["ball_speed"] * min(speed / 2.0, 1.0)

    def _direction_reward(self, state: WorldState, contact_happened: bool) -> float:
        if not contact_happened:
            return 0.0
        velocity = np.array(state.ball_velocity[:2], dtype=np.float64)
        speed = float(np.linalg.norm(velocity))
        if speed <= 1e-6:
            return 0.0
        target = np.array(
            [
                math.cos(math.radians(self.goal_direction_deg)),
                math.sin(math.radians(self.goal_direction_deg)),
            ],
            dtype=np.float64,
        )
        cosine = float(np.dot(velocity / speed, target))
        return self.weights["direction"] * max(cosine, 0.0)

    def _stability_reward(self, state: WorldState, fsm_state: KickState) -> float:
        if fsm_state not in (KickState.RECOVER, KickState.STABLE):
            return 0.0
        roll, pitch = quaternion_to_roll_pitch(state.torso_orientation)
        tilt = abs(roll) + abs(pitch)
        return self.weights["stability"] * max(0.0, 1.0 - tilt / math.radians(25.0))

    def _contact_reward(self, contact_happened: bool) -> float:
        if not contact_happened or self._contact_reward_given:
            return 0.0
        self._contact_reward_given = True
        return self.weights["contact"]

    def _goal_reward(self, state: WorldState, done: bool) -> float:
        if not done:
            return 0.0
        goal_x = float(state.goal_position[0])
        if state.ball_position[0] >= goal_x:
            return self.weights["goal"]
        return 0.0

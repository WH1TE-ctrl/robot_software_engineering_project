"""Configurable Mock environment for early kick-control development."""

from __future__ import annotations

import math
import random
from typing import Any

from common.enums import ActionType, SimulationStatus
from common.exceptions import EnvironmentError
from common.interfaces import RobotAction, WorldState
from project3_kick_control.control.kick_aim import chip_params, is_chip_kick
from project3_kick_control.environment.base_env import BaseKickEnvironment


class MockKickEnvironment(BaseKickEnvironment):
    """A lightweight deterministic-enough environment for interface testing.

    The Mock environment simulates the minimum behavior needed before the real
    MuJoCo backend exists: fixed robot state, configurable ball position, a
    kick impulse derived from direction and strength, stochastic contact, and
    simple failure modes.
    """

    def __init__(self) -> None:
        self.config: dict[str, Any] = {}
        self.rng = random.Random()
        self.time = 0.0
        self.step_index = 0
        self.done = False
        self.closed = False
        self.status = SimulationStatus.RUNNING
        self.joint_names: list[str] = []
        self.joint_positions: list[float] = []
        self.joint_velocities: list[float] = []
        self.joint_torques: list[float] = []
        self.torso_position = [0.0, 0.0, 0.75]
        self.torso_orientation = [1.0, 0.0, 0.0, 0.0]
        self.torso_linear_velocity = [0.0, 0.0, 0.0]
        self.torso_angular_velocity = [0.0, 0.0, 0.0]
        self.ball_position = [0.35, -0.08, 0.11]
        self.ball_velocity = [0.0, 0.0, 0.0]
        self.goal_position = [3.0, 0.0, 0.5]
        self.goal_width = 1.5
        self.goal_height = 1.0
        self.field_bounds = [-1.0, 4.0, -2.0, 2.0]
        self.last_action: RobotAction | None = None
        self.contact_happened = False
        self.robot_fell = False
        self.failure_reason = ""

    def reset(self, config: dict[str, Any], seed: int) -> WorldState:
        """Reset Mock state from a validated configuration."""

        self.config = config
        self.rng.seed(seed)
        self.time = 0.0
        self.step_index = 0
        self.done = False
        self.closed = False
        self.status = SimulationStatus.RUNNING
        self.contact_happened = False
        self.robot_fell = False
        self.failure_reason = ""
        self.last_action = None

        self.joint_names = self._extract_joint_names(config)
        self.joint_positions = [0.0 for _ in self.joint_names]
        self.joint_velocities = [0.0 for _ in self.joint_names]
        self.joint_torques = [0.0 for _ in self.joint_names]
        self.torso_position = [0.0, 0.0, 0.75]
        self.torso_orientation = [1.0, 0.0, 0.0, 0.0]
        self.torso_linear_velocity = [0.0, 0.0, 0.0]
        self.torso_angular_velocity = [0.0, 0.0, 0.0]
        self.ball_position = [float(value) for value in config["ball"]["initial_position"]]
        self.ball_velocity = [0.0, 0.0, 0.0]
        self.goal_position = [float(value) for value in config["goal"]["center"]]
        self.goal_width = float(config["goal"]["width"])
        self.goal_height = float(config["goal"]["height"])

        return self.get_state()

    def get_state(self) -> WorldState:
        """Return the current world state."""

        return WorldState(
            timestamp=self.time,
            step_index=self.step_index,
            joint_names=list(self.joint_names),
            joint_positions=list(self.joint_positions),
            joint_velocities=list(self.joint_velocities),
            joint_torques=list(self.joint_torques),
            torso_position=list(self.torso_position),
            torso_orientation=list(self.torso_orientation),
            torso_linear_velocity=list(self.torso_linear_velocity),
            torso_angular_velocity=list(self.torso_angular_velocity),
            left_foot_contact=True,
            right_foot_contact=not self.contact_happened,
            ball_position=list(self.ball_position),
            ball_velocity=list(self.ball_velocity),
            goal_position=list(self.goal_position),
            goal_width=self.goal_width,
            goal_height=self.goal_height,
            field_bounds=list(self.field_bounds),
            simulation_status=self.status,
        )

    def apply_action(self, action: RobotAction) -> None:
        """Apply the latest action and update joint targets when provided."""

        if self.closed:
            raise EnvironmentError("Cannot apply action after environment is closed")

        self.last_action = action
        if action.action_type == ActionType.STOP:
            self.status = SimulationStatus.STOPPED
            self.done = True
            self.ball_velocity = [0.0, 0.0, 0.0]
            return
        if action.action_type == ActionType.RESET:
            self.reset(self.config, int(self.config["experiment"]["seed"]))
            return

        if action.target_positions:
            self.joint_positions = list(action.target_positions)
        if action.target_velocities:
            self.joint_velocities = list(action.target_velocities)
        if action.target_torques:
            self.joint_torques = list(action.target_torques)

    def step(self, dt: float | None = None) -> WorldState:
        """Advance ball and robot state by one Mock simulation step."""

        if self.closed:
            raise EnvironmentError("Cannot step after environment is closed")
        if self.done:
            return self.get_state()

        step_dt = float(dt if dt is not None else self.config["simulation"]["timestep"])
        if step_dt <= 0.0:
            raise EnvironmentError(f"dt must be positive, got {step_dt}")

        self.time += step_dt
        self.step_index += 1

        if self.last_action and self.last_action.action_type == ActionType.KICK:
            self._maybe_trigger_kick_contact(self.last_action)

        self._advance_ball(step_dt)
        self._maybe_trigger_fall()

        max_duration = float(self.config["simulation"]["max_duration"])
        if self.time >= max_duration:
            self.done = True
            self.status = SimulationStatus.FINISHED

        return self.get_state()

    def is_done(self) -> bool:
        """Return whether the Mock episode has terminated."""

        return self.done

    def render_frame(self) -> Any:
        """Render a simple top-down Mock scene as a BGR numpy array."""

        import cv2
        import numpy as np

        width, height = 640, 480
        frame = np.full((height, width, 3), 230, dtype=np.uint8)
        x_min, x_max, y_min, y_max = self.field_bounds

        def to_px(x: float, y: float) -> tuple[int, int]:
            px = int((x - x_min) / max(x_max - x_min, 1e-6) * (width - 40) + 20)
            py = int((y_max - y) / max(y_max - y_min, 1e-6) * (height - 80) + 40)
            return px, py

        cv2.rectangle(frame, to_px(x_min, y_min), to_px(x_max, y_max), (180, 200, 180), 2)
        goal_x = self.goal_position[0]
        goal_y = self.goal_position[1]
        goal_top = to_px(goal_x, goal_y + self.goal_width / 2.0)
        goal_bottom = to_px(goal_x, goal_y - self.goal_width / 2.0)
        cv2.line(frame, goal_top, goal_bottom, (0, 0, 255), 4)

        robot_px = to_px(self.torso_position[0], self.torso_position[1])
        ball_px = to_px(self.ball_position[0], self.ball_position[1])
        cv2.circle(frame, robot_px, 12, (255, 0, 0), -1)
        cv2.circle(frame, ball_px, 8, (0, 128, 255), -1)
        return frame

    def close(self) -> None:
        """Mark the Mock environment as closed."""

        self.closed = True

    def _extract_joint_names(self, config: dict[str, Any]) -> list[str]:
        keyframes = config.get("keyframes", {})
        prepare = keyframes.get("PREPARE", {})
        positions = prepare.get("joint_positions", {})
        if not isinstance(positions, dict) or not positions:
            raise EnvironmentError("keyframes.PREPARE.joint_positions must define joints")
        return list(positions)

    def _maybe_trigger_kick_contact(self, action: RobotAction) -> None:
        if self.contact_happened:
            return

        mock = self.config["mock"]
        failure_mode = mock.get("failure_mode", "none")
        if failure_mode == "nan":
            self.ball_velocity = [float("nan"), 0.0, 0.0]
            self.failure_reason = "mock_nan_failure"
            self.status = SimulationStatus.FAILED
            self.done = True
            return
        if failure_mode == "timeout":
            return
        if failure_mode == "no_contact":
            self.failure_reason = "mock_no_contact"
            return

        success_probability = float(mock["success_probability"])
        if self.rng.random() > success_probability:
            self.failure_reason = "mock_contact_probability_miss"
            return

        self.contact_happened = True
        direction_noise = self.rng.gauss(0.0, float(mock["direction_noise_deg"]))
        direction_rad = math.radians(float(action.kick_direction_deg) + direction_noise)
        base_speed = 0.4 + 2.4 * float(action.kick_strength)
        speed = max(0.0, base_speed + self.rng.gauss(0.0, float(mock["speed_noise_std"])))
        if is_chip_kick(self.config):
            params = chip_params(self.config)
            loft = math.radians(params["target_loft_deg"])
            z_boost = max(1.0, params["post_contact_z_boost"])
            self.ball_velocity = [
                speed * math.cos(direction_rad) * math.cos(loft),
                speed * math.sin(direction_rad) * math.cos(loft),
                speed * math.sin(loft) * z_boost,
            ]
        else:
            self.ball_velocity = [
                speed * math.cos(direction_rad),
                speed * math.sin(direction_rad),
                0.0,
            ]

    def _advance_ball(self, dt: float) -> None:
        if any(not math.isfinite(value) for value in self.ball_velocity):
            self.status = SimulationStatus.FAILED
            self.done = True
            if not self.failure_reason:
                self.failure_reason = "ball_velocity_not_finite"
            return

        # 仅 chip 模式施加重力，避免改变现有平踢 Mock 主线轨迹。
        ground_z = float(self.config.get("ball", {}).get("radius", 0.11))
        if is_chip_kick(self.config):
            self.ball_velocity[2] -= 9.81 * dt

        for index in range(3):
            self.ball_position[index] += self.ball_velocity[index] * dt

        if is_chip_kick(self.config) and self.ball_position[2] < ground_z:
            self.ball_position[2] = ground_z
            if self.ball_velocity[2] < 0.0:
                self.ball_velocity[2] *= -0.35

        friction = float(self.config["mock"]["ball_friction"])
        decay = max(0.0, 1.0 - friction * dt)
        self.ball_velocity[0] *= decay
        self.ball_velocity[1] *= decay
        if is_chip_kick(self.config):
            # 空中摩擦更弱，保留抛物线可见性。
            self.ball_velocity[2] *= max(0.0, 1.0 - 0.25 * friction * dt)
        else:
            self.ball_velocity[2] *= decay

        if self.ball_position[0] >= self.goal_position[0] + 0.1:
            self.done = True
            self.status = SimulationStatus.FINISHED

    def _maybe_trigger_fall(self) -> None:
        if self.robot_fell:
            return
        mock = self.config["mock"]
        if mock.get("failure_mode") == "fall" or self.rng.random() < float(mock["fall_probability"]) * 0.001:
            self.robot_fell = True
            self.torso_position[2] = 0.35
            self.status = SimulationStatus.FAILED
            self.done = True
            self.failure_reason = "mock_robot_fell"

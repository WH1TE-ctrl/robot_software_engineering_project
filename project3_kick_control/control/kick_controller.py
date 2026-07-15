"""Rule-based kick controller driven by keyframes and quintic trajectories."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from common.enums import ActionStatus, ActionType, KickState
from common.exceptions import ControlError
from common.interfaces import RobotAction, TaskCommand, WorldState
from project3_kick_control.control.balance_controller import BalanceController
from project3_kick_control.control.keyframes import Keyframe, KeyframeLibrary
from project3_kick_control.control.trajectory import QuinticTrajectoryPlanner


@dataclass(frozen=True)
class ControllerDebugInfo:
    """Small debug bundle for tests and later logging."""

    state: str
    keyframe: str
    phase_time: float
    duration: float


class KickController:
    """Convert FSM phases into joint-position actions."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.keyframes = KeyframeLibrary.from_config(config)
        self.trajectory = QuinticTrajectoryPlanner()
        self.balance_controller = BalanceController(config)
        self._phase_start_positions: dict[str, np.ndarray] = {}
        self._last_debug: ControllerDebugInfo | None = None

    @property
    def last_debug(self) -> ControllerDebugInfo | None:
        """Return debug information for the last computed action."""

        return self._last_debug

    def compute_action(
        self,
        *,
        fsm_state: KickState,
        phase_time: float,
        world_state: WorldState,
        command: TaskCommand,
    ) -> RobotAction:
        """Compute a robot action for the current FSM state."""

        if fsm_state == KickState.CONTACT:
            keyframe = self._parameterized_keyframe(self.keyframes.get(KickState.CONTACT.value), command)
            action_type = ActionType.KICK
        elif fsm_state.value in self.keyframes.names():
            keyframe = self._parameterized_keyframe(self.keyframes.get(fsm_state.value), command)
            action_type = ActionType.JOINT_POSITION
        elif fsm_state == KickState.STABLE:
            return RobotAction(
                action_id="kick-controller-stable",
                timestamp=world_state.timestamp,
                action_type=ActionType.STAND,
                joint_names=list(world_state.joint_names),
                target_positions=list(world_state.joint_positions),
                target_velocities=[0.0 for _ in world_state.joint_names],
                duration=0.0,
                kick_leg=command.kick_leg,
                kick_direction_deg=command.kick_direction_deg,
                kick_strength=command.kick_strength,
                status=ActionStatus.COMPLETED,
            )
        elif fsm_state in (KickState.STOPPED, KickState.FAILED):
            return RobotAction(
                action_id=f"kick-controller-{fsm_state.value.lower()}",
                timestamp=world_state.timestamp,
                action_type=ActionType.STOP,
                status=ActionStatus.STOPPED if fsm_state == KickState.STOPPED else ActionStatus.FAILED,
            )
        else:
            return RobotAction(
                action_id="kick-controller-idle",
                timestamp=world_state.timestamp,
                action_type=ActionType.STAND,
                status=ActionStatus.PENDING,
            )

        joint_names = self.keyframes.joint_names()
        self._validate_world_joints(world_state, joint_names)
        start = self._phase_start_positions.setdefault(
            fsm_state.value,
            np.asarray(world_state.joint_positions, dtype=float),
        )
        target = np.asarray([keyframe.joint_positions[name] for name in joint_names], dtype=float)
        target_vel = np.asarray([keyframe.joint_velocities[name] for name in joint_names], dtype=float)
        zeros = np.zeros_like(target)

        point = self.trajectory.evaluate(
            start,
            target,
            zeros,
            target_vel,
            zeros,
            zeros,
            keyframe.duration,
            phase_time,
        )
        self._last_debug = ControllerDebugInfo(
            state=fsm_state.value,
            keyframe=keyframe.name,
            phase_time=phase_time,
            duration=keyframe.duration,
        )

        target_positions = np.asarray(point.position, dtype=float)
        target_positions = self._apply_balance_correction(
            target_positions=target_positions,
            joint_names=joint_names,
            world_state=world_state,
            command=command,
            fsm_state=fsm_state,
        )

        return RobotAction(
            action_id=f"kick-controller-{fsm_state.value.lower()}",
            timestamp=world_state.timestamp,
            action_type=action_type,
            joint_names=joint_names,
            target_positions=target_positions.tolist(),
            target_velocities=np.asarray(point.velocity, dtype=float).tolist(),
            duration=keyframe.duration,
            kick_leg=command.kick_leg,
            kick_direction_deg=command.kick_direction_deg,
            kick_strength=command.kick_strength,
            status=ActionStatus.RUNNING,
        )

    def reset_phase(self, state: KickState) -> None:
        """Forget cached start positions for one phase."""

        self._phase_start_positions.pop(state.value, None)

    def reset_all_phases(self) -> None:
        """Forget cached start positions for all phases."""

        self._phase_start_positions.clear()

    def _parameterized_keyframe(self, keyframe: Keyframe, command: TaskCommand) -> Keyframe:
        direction = float(command.kick_direction_deg)
        strength = float(command.kick_strength)
        joint_positions = dict(keyframe.joint_positions)
        joint_velocities = dict(keyframe.joint_velocities)

        if keyframe.name in {"FORWARD_SWING", "CONTACT"}:
            joint_names = list(joint_positions)
            if len(joint_names) >= 3:
                joint_positions[joint_names[2]] += 0.10 * (strength - 0.7)
                joint_velocities[joint_names[2]] *= max(0.5, 0.6 + strength)
            if len(joint_names) >= 6:
                joint_positions[joint_names[5]] += np.deg2rad(direction) * 0.15

        duration = keyframe.duration
        if keyframe.name == "FORWARD_SWING":
            duration = max(0.08, keyframe.duration * (1.2 - 0.4 * strength))

        return Keyframe(
            name=keyframe.name,
            duration=duration,
            joint_positions=joint_positions,
            joint_velocities=joint_velocities,
            kp_scale=keyframe.kp_scale,
            kd_scale=keyframe.kd_scale,
            transition_type=keyframe.transition_type,
        )

    def _validate_world_joints(self, world_state: WorldState, expected_joint_names: list[str]) -> None:
        if list(world_state.joint_names) != expected_joint_names:
            raise ControlError(
                "WorldState joint_names must match keyframe joint order: "
                f"expected {expected_joint_names}, got {world_state.joint_names}"
            )

    def _apply_balance_correction(
        self,
        *,
        target_positions: np.ndarray,
        joint_names: list[str],
        world_state: WorldState,
        command: TaskCommand,
        fsm_state: KickState,
    ) -> np.ndarray:
        support_leg = "left" if str(command.kick_leg) == "right" else "right"
        correction = self.balance_controller.compute_correction(
            world_state,
            support_leg=support_leg,
            phase=fsm_state.value,
        )
        if not correction.enabled or correction.failure_reason:
            return target_positions

        corrected = np.array(target_positions, dtype=float, copy=True)
        index_by_name = {name: index for index, name in enumerate(joint_names)}
        if "joint_00" in index_by_name:
            corrected[index_by_name["joint_00"]] += correction.support_hip_roll_correction
        if "joint_01" in index_by_name:
            corrected[index_by_name["joint_01"]] += correction.support_ankle_roll_correction
        if "joint_04" in index_by_name:
            corrected[index_by_name["joint_04"]] += correction.support_ankle_pitch_correction
        return corrected

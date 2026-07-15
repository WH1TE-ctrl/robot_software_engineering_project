"""Kick controller that drives all 23 Booster T1 position actuators."""

from __future__ import annotations

from typing import Any

import numpy as np

from common.enums import ActionStatus, ActionType, KickState
from common.interfaces import RobotAction, TaskCommand, WorldState
from project3_kick_control.control.balance_controller import BalanceController
from project3_kick_control.control.kick_fsm import TIMING_KEYS
from project3_kick_control.control.t1_kick_targets import build_phase_targets, compute_t1_target, kick_leg_actuator_indices
from project3_kick_control.control.trajectory import QuinticTrajectoryPlanner
from project3_kick_control.environment.t1_scene import T1_ACTUATOR_ORDER


class T1KickController:
    """Map FSM phases to full T1 ctrl targets for MuJoCo visualization."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.balance = BalanceController(config)
        self._phase_start_q: np.ndarray | None = None
        self._phase_start_dq: np.ndarray | None = None
        self._active_fsm_state: KickState | None = None
        self._last_commanded_q: np.ndarray | None = None
        self._last_commanded_dq: np.ndarray | None = None
        self._post_contact_active = False
        self._post_contact_t0 = 0.0
        self._post_contact_kick_indices: tuple[int, ...] = ()
        self._post_contact_kick_q0: np.ndarray | None = None
        self._post_contact_kick_dq0: np.ndarray | None = None
        self._post_contact_retract_q: np.ndarray | None = None
        self._post_contact_recover_q: np.ndarray | None = None
        self._quintic = QuinticTrajectoryPlanner()

    def reset(self, world_state: WorldState) -> None:
        """Capture the initial joint pose for the first active phase."""

        self._phase_start_q = np.asarray(world_state.joint_positions, dtype=float)
        self._phase_start_dq = np.zeros(len(T1_ACTUATOR_ORDER), dtype=float)
        self._active_fsm_state = None
        self._last_commanded_q = None
        self._last_commanded_dq = None
        self._post_contact_active = False
        self._post_contact_t0 = 0.0
        self._post_contact_kick_indices = ()
        self._post_contact_kick_q0 = None
        self._post_contact_kick_dq0 = None
        self._post_contact_retract_q = None
        self._post_contact_recover_q = None

    def post_contact_armed(self) -> bool:
        return self._post_contact_active

    def begin_post_contact_retract(self, world_state: WorldState, command: TaskCommand) -> None:
        """Capture the contact pose and drive one continuous kick-leg retract/recover."""

        indices = tuple(kick_leg_actuator_indices(command.kick_leg))
        if not indices:
            return
        targets = build_phase_targets(self.config)
        q = np.asarray(world_state.joint_positions, dtype=float)
        self._post_contact_active = True
        self._post_contact_t0 = float(world_state.timestamp)
        self._post_contact_kick_indices = indices
        self._post_contact_kick_q0 = q[list(indices)].copy()
        if self._last_commanded_dq is not None:
            self._post_contact_kick_dq0 = self._last_commanded_dq[list(indices)].copy()
        else:
            self._post_contact_kick_dq0 = np.zeros(len(indices), dtype=float)
        self._post_contact_retract_q = targets["retract"][list(indices)].copy()
        self._post_contact_recover_q = targets["recover"][list(indices)].copy()
        self._active_fsm_state = None

    def _capture_phase_start(self, fsm_state: KickState, world_state: WorldState) -> None:
        if self._active_fsm_state != fsm_state:
            phase_continuous = bool(
                self.config.get("simulation", {}).get("t1_phase_continuous", False)
            )
            if phase_continuous and self._last_commanded_q is not None:
                self._phase_start_q = self._last_commanded_q.copy()
                self._phase_start_dq = (
                    self._last_commanded_dq.copy()
                    if self._last_commanded_dq is not None
                    else np.zeros(len(T1_ACTUATOR_ORDER), dtype=float)
                )
            else:
                self._phase_start_q = np.asarray(world_state.joint_positions, dtype=float)
                self._phase_start_dq = np.zeros(len(T1_ACTUATOR_ORDER), dtype=float)
            self._active_fsm_state = fsm_state

    def compute_action(
        self,
        *,
        fsm_state: KickState,
        phase_time: float,
        world_state: WorldState,
        command: TaskCommand,
    ) -> RobotAction:
        current_q = np.asarray(world_state.joint_positions, dtype=float)
        if self._phase_start_q is None:
            self.reset(world_state)

        timing_key = TIMING_KEYS.get(fsm_state)
        phase_duration = float(self.config.get("timing", {}).get(timing_key, 0.5)) if timing_key else 0.5

        if fsm_state in (KickState.STOPPED, KickState.FAILED):
            return RobotAction(
                action_id=f"t1-kick-{fsm_state.value.lower()}",
                timestamp=world_state.timestamp,
                action_type=ActionType.STOP,
                status=ActionStatus.STOPPED if fsm_state == KickState.STOPPED else ActionStatus.FAILED,
            )
        if fsm_state == KickState.IDLE:
            return RobotAction(
                action_id="t1-kick-idle",
                timestamp=world_state.timestamp,
                action_type=ActionType.STAND,
                status=ActionStatus.PENDING,
            )

        self._capture_phase_start(fsm_state, world_state)
        q_des, q_vel = compute_t1_target(
            fsm_state=fsm_state.value,
            phase_time=phase_time,
            phase_duration=phase_duration,
            phase_start_q=self._phase_start_q if self._phase_start_q is not None else current_q,
            phase_start_dq=self._phase_start_dq,
            config=self.config,
        )
        q_des = self._apply_balance(q_des, fsm_state, world_state, command)
        q_des, q_vel = self._apply_post_contact_kick_leg(
            q_des,
            q_vel,
            fsm_state=fsm_state,
            world_state=world_state,
        )
        self._last_commanded_q = q_des.copy()
        self._last_commanded_dq = q_vel.copy()
        action_type = ActionType.KICK if fsm_state == KickState.CONTACT else ActionType.JOINT_POSITION
        return RobotAction(
            action_id=f"t1-kick-{fsm_state.value.lower()}",
            timestamp=world_state.timestamp,
            action_type=action_type,
            joint_names=list(T1_ACTUATOR_ORDER),
            target_positions=q_des.tolist(),
            target_velocities=q_vel.tolist(),
            duration=phase_duration,
            kick_leg=command.kick_leg,
            kick_direction_deg=command.kick_direction_deg,
            kick_strength=command.kick_strength,
            status=ActionStatus.RUNNING,
        )

    def _apply_balance(
        self,
        q_des: np.ndarray,
        fsm_state: KickState,
        world_state: WorldState,
        command: TaskCommand,
    ) -> np.ndarray:
        support_leg = "left" if command.kick_leg == "right" else "right"
        correction = self.balance.compute_correction(
            world_state,
            support_leg=support_leg,
            phase=fsm_state.value,
        )
        if not correction.enabled:
            return q_des

        out = q_des.copy()
        names = {name: index for index, name in enumerate(T1_ACTUATOR_ORDER)}
        prefix = "Left" if support_leg == "left" else "Right"
        if f"{prefix}_Hip_Roll" in names:
            out[names[f"{prefix}_Hip_Roll"]] += correction.support_hip_roll_correction
        if f"{prefix}_Ankle_Roll" in names:
            out[names[f"{prefix}_Ankle_Roll"]] += correction.support_ankle_roll_correction
        if f"{prefix}_Ankle_Pitch" in names:
            out[names[f"{prefix}_Ankle_Pitch"]] += correction.support_ankle_pitch_correction
        if "Waist" in names:
            out[names["Waist"]] += correction.torso_pitch_correction
        return out

    def _apply_post_contact_kick_leg(
        self,
        q_des: np.ndarray,
        q_vel: np.ndarray,
        *,
        fsm_state: KickState,
        world_state: WorldState,
    ) -> tuple[np.ndarray, np.ndarray]:
        if not self._post_contact_active or not self._post_contact_kick_indices:
            return q_des, q_vel
        if (
            self._post_contact_kick_q0 is None
            or self._post_contact_kick_dq0 is None
            or self._post_contact_retract_q is None
            or self._post_contact_recover_q is None
        ):
            return q_des, q_vel

        sim = self.config.get("simulation", {})
        retract_sec = max(0.12, float(sim.get("t1_post_contact_retract_sec", 0.50)))
        recover_sec = max(0.12, float(sim.get("t1_post_contact_recover_sec", 0.70)))
        elapsed = max(0.0, float(world_state.timestamp) - self._post_contact_t0)
        zero = np.zeros_like(self._post_contact_kick_q0)

        out_q = q_des.copy()
        out_vel = q_vel.copy()
        idx = list(self._post_contact_kick_indices)

        if elapsed <= retract_sec:
            point = self._quintic.evaluate(
                self._post_contact_kick_q0,
                self._post_contact_retract_q,
                self._post_contact_kick_dq0,
                zero,
                zero,
                zero,
                retract_sec,
                elapsed,
            )
        elif elapsed <= retract_sec + recover_sec:
            retract_end = self._quintic.evaluate(
                self._post_contact_kick_q0,
                self._post_contact_retract_q,
                self._post_contact_kick_dq0,
                zero,
                zero,
                zero,
                retract_sec,
                retract_sec,
            )
            seg_t = elapsed - retract_sec
            point = self._quintic.evaluate(
                self._post_contact_retract_q,
                self._post_contact_recover_q,
                retract_end.velocity,
                zero,
                zero,
                zero,
                recover_sec,
                seg_t,
            )
        else:
            out_q[idx] = self._post_contact_recover_q
            out_vel[idx] = 0.0
            if fsm_state in (KickState.RECOVER, KickState.STABLE):
                self._post_contact_active = False
            return out_q, out_vel

        out_q[idx] = np.asarray(point.position, dtype=float)
        out_vel[idx] = np.asarray(point.velocity, dtype=float)
        return out_q, out_vel

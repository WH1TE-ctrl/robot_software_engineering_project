"""Finite state machine for the flat-kick / chip-kick task.

Chip（高踢）复用同一阶段序列，姿态与触球冲量由配置 `kick.mode=chip` 控制。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from common.enums import ActionStatus, ActionType, KickState, TaskCommandType
from common.exceptions import ControlError
from common.interfaces import RobotAction, TaskCommand, WorldState


ACTIVE_SEQUENCE: tuple[KickState, ...] = (
    KickState.PREPARE,
    KickState.SHIFT_WEIGHT,
    KickState.LIFT_LEG,
    KickState.BACK_SWING,
    KickState.FORWARD_SWING,
    KickState.CONTACT,
    KickState.RETRACT,
    KickState.RECOVER,
    KickState.STABLE,
)

TIMING_KEYS: dict[KickState, str] = {
    KickState.PREPARE: "prepare",
    KickState.SHIFT_WEIGHT: "shift_weight",
    KickState.LIFT_LEG: "lift_leg",
    KickState.BACK_SWING: "back_swing",
    KickState.FORWARD_SWING: "forward_swing",
    KickState.CONTACT: "contact",
    KickState.RETRACT: "retract",
    KickState.RECOVER: "recover",
}


@dataclass(frozen=True)
class StateSpec:
    """Static requirements for one FSM state."""

    state: KickState
    goal: str
    next_state: KickState | None
    timing_key: str | None
    stop_allowed: bool = True
    reset_allowed: bool = True


STATE_SPECS: dict[KickState, StateSpec] = {
    KickState.IDLE: StateSpec(
        state=KickState.IDLE,
        goal="Wait for a KICK command.",
        next_state=KickState.PREPARE,
        timing_key=None,
    ),
    KickState.PREPARE: StateSpec(
        state=KickState.PREPARE,
        goal="Move robot to a prepared standing pose.",
        next_state=KickState.SHIFT_WEIGHT,
        timing_key="prepare",
    ),
    KickState.SHIFT_WEIGHT: StateSpec(
        state=KickState.SHIFT_WEIGHT,
        goal="Shift center of mass to the support side.",
        next_state=KickState.LIFT_LEG,
        timing_key="shift_weight",
    ),
    KickState.LIFT_LEG: StateSpec(
        state=KickState.LIFT_LEG,
        goal="Lift the kicking leg.",
        next_state=KickState.BACK_SWING,
        timing_key="lift_leg",
    ),
    KickState.BACK_SWING: StateSpec(
        state=KickState.BACK_SWING,
        goal="Swing the kicking leg backward.",
        next_state=KickState.FORWARD_SWING,
        timing_key="back_swing",
    ),
    KickState.FORWARD_SWING: StateSpec(
        state=KickState.FORWARD_SWING,
        goal="Swing the kicking leg forward.",
        next_state=KickState.CONTACT,
        timing_key="forward_swing",
    ),
    KickState.CONTACT: StateSpec(
        state=KickState.CONTACT,
        goal="Contact the ball and transfer velocity.",
        next_state=KickState.RETRACT,
        timing_key="contact",
    ),
    KickState.RETRACT: StateSpec(
        state=KickState.RETRACT,
        goal="Retract the kicking leg.",
        next_state=KickState.RECOVER,
        timing_key="retract",
    ),
    KickState.RECOVER: StateSpec(
        state=KickState.RECOVER,
        goal="Recover to a stable standing pose.",
        next_state=KickState.STABLE,
        timing_key="recover",
    ),
    KickState.STABLE: StateSpec(
        state=KickState.STABLE,
        goal="Confirm stable terminal state.",
        next_state=None,
        timing_key=None,
    ),
    KickState.STOPPED: StateSpec(
        state=KickState.STOPPED,
        goal="Safe stopped terminal state.",
        next_state=None,
        timing_key=None,
    ),
    KickState.FAILED: StateSpec(
        state=KickState.FAILED,
        goal="Failed terminal state with reason.",
        next_state=None,
        timing_key=None,
    ),
}


class KickStateMachine:
    """Finite state machine for a rule-based flat-kick sequence."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.state = KickState.IDLE
        self.command: TaskCommand | None = None
        self.state_elapsed = 0.0
        self.total_elapsed = 0.0
        self.failure_stage = ""
        self.failure_reason = ""
        self.history: list[dict[str, Any]] = []
        self._record("enter", "initialized")

    def reset(self) -> None:
        """Reset runtime state and return to IDLE."""

        self.state = KickState.IDLE
        self.command = None
        self.state_elapsed = 0.0
        self.total_elapsed = 0.0
        self.failure_stage = ""
        self.failure_reason = ""
        self.history.clear()
        self._record("reset", "returned_to_idle")

    def start(self, command: TaskCommand) -> None:
        """Start a kick command from IDLE."""

        if self.state != KickState.IDLE:
            raise ControlError(f"Cannot start command while state is {self.state.value}")
        if command.command_type == TaskCommandType.STOP:
            self.handle_stop()
            return
        if command.command_type == TaskCommandType.RESET:
            self.reset()
            return
        if command.command_type != TaskCommandType.KICK:
            self.fail(self.state.value, f"unsupported_command_{command.command_type.value}")
            return

        self.command = command
        self._transition(KickState.PREPARE, "kick_command_started")

    def update(self, state: WorldState, dt: float) -> RobotAction:
        """Advance the FSM and return an action for the current phase."""

        if dt < 0.0:
            raise ControlError(f"dt must be non-negative, got {dt}")
        if self.state in (KickState.STOPPED, KickState.FAILED, KickState.STABLE):
            return self._action_for_state(state)
        if self.command is None:
            return self._action_for_state(state)

        self.total_elapsed += dt
        self.state_elapsed += dt
        if self.total_elapsed > float(self.command.timeout):
            return self.fail(self.state.value, "command_timeout")

        spec = STATE_SPECS[self.state]
        if spec.timing_key is not None:
            duration = self._duration_for_state(self.state)
            timeout = self._timeout_for_state(self.state)
            if self.state_elapsed > timeout:
                return self.fail(self.state.value, "state_timeout")
            if self.state_elapsed >= duration and spec.next_state is not None:
                self._transition(spec.next_state, f"{self.state.value.lower()}_completed")

        return self._action_for_state(state)

    def handle_stop(self) -> RobotAction:
        """Enter STOPPED and return a safe stop action."""

        self._transition(KickState.STOPPED, "stop_command")
        return RobotAction(
            action_id=f"fsm-{len(self.history):04d}-stop",
            timestamp=self.total_elapsed,
            action_type=ActionType.STOP,
            status=ActionStatus.STOPPED,
        )

    def handle_reset(self) -> RobotAction:
        """Reset to IDLE and return a reset action."""

        self.reset()
        return RobotAction(
            action_id=f"fsm-{len(self.history):04d}-reset",
            timestamp=self.total_elapsed,
            action_type=ActionType.RESET,
            status=ActionStatus.COMPLETED,
        )

    def fail(self, stage: str, reason: str) -> RobotAction:
        """Enter FAILED and return a safe stop action."""

        self.failure_stage = stage
        self.failure_reason = reason
        self._transition(KickState.FAILED, reason)
        return RobotAction(
            action_id=f"fsm-{len(self.history):04d}-failed",
            timestamp=self.total_elapsed,
            action_type=ActionType.STOP,
            status=ActionStatus.FAILED,
        )

    def is_terminal(self) -> bool:
        """Return whether the FSM is in a terminal state."""

        return self.state in (KickState.STABLE, KickState.STOPPED, KickState.FAILED)

    def get_history(self) -> list[dict[str, Any]]:
        """Return a copy of the state transition history."""

        return [dict(item) for item in self.history]

    def _duration_for_state(self, state: KickState) -> float:
        timing_key = TIMING_KEYS[state]
        return float(self.config["timing"][timing_key])

    def _timeout_for_state(self, state: KickState) -> float:
        duration = self._duration_for_state(state)
        configured = self.config.get("fsm", {}).get("state_timeouts", {}).get(state.value)
        if configured is not None:
            return float(configured)
        return max(duration * 2.5, duration + 0.1)

    def _transition(self, next_state: KickState, reason: str) -> None:
        old_state = self.state
        self.state = next_state
        self.state_elapsed = 0.0
        self._record("transition", reason, from_state=old_state.value)

    def _record(self, event: str, reason: str, *, from_state: str | None = None) -> None:
        self.history.append(
            {
                "time": self.total_elapsed,
                "state": self.state.value,
                "from_state": from_state or "",
                "event": event,
                "reason": reason,
                "failure_stage": self.failure_stage,
                "failure_reason": self.failure_reason,
            }
        )

    def _action_for_state(self, state: WorldState) -> RobotAction:
        command = self.command
        kick_leg = command.kick_leg if command else self.config["kick"]["leg"]
        direction = command.kick_direction_deg if command else float(self.config["kick"]["direction_deg"])
        strength = command.kick_strength if command else float(self.config["kick"]["strength"])

        if self.state == KickState.IDLE:
            action_type = ActionType.STAND
            status = ActionStatus.PENDING
        elif self.state == KickState.CONTACT:
            action_type = ActionType.KICK
            status = ActionStatus.RUNNING
        elif self.state == KickState.STOPPED:
            action_type = ActionType.STOP
            status = ActionStatus.STOPPED
        elif self.state == KickState.FAILED:
            action_type = ActionType.STOP
            status = ActionStatus.FAILED
        elif self.state == KickState.STABLE:
            action_type = ActionType.STAND
            status = ActionStatus.COMPLETED
        else:
            action_type = ActionType.JOINT_POSITION
            status = ActionStatus.RUNNING

        return RobotAction(
            action_id=f"fsm-{len(self.history):04d}-{self.state.value.lower()}",
            timestamp=state.timestamp,
            action_type=action_type,
            joint_names=list(state.joint_names),
            target_positions=list(state.joint_positions),
            target_velocities=[0.0 for _ in state.joint_names],
            duration=self._duration_for_state(self.state) if self.state in TIMING_KEYS else 0.0,
            kick_leg=kick_leg,
            kick_direction_deg=float(direction),
            kick_strength=float(strength),
            status=status,
        )

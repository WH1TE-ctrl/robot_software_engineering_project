"""Rule reference controller plus bounded residual joint corrections."""

from __future__ import annotations

from typing import Any

import numpy as np

from common.enums import KickState
from common.interfaces import RobotAction, TaskCommand, WorldState
from project3_kick_control.control.kick_controller import KickController
from project3_kick_control.rl.residual_policy import apply_residual


class ResidualKickController:
    """Wrap ``KickController`` and add clipped residual joint deltas (CR-006)."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.base = KickController(config)
        self.max_residual = float(config.get("rl", {}).get("max_residual", 0.08))

    def reset(self, world_state: WorldState) -> None:
        """Reset internal phase tracking on the wrapped controller."""

        self.base._phase_start_positions.clear()

    def compute_action(
        self,
        *,
        fsm_state: KickState,
        phase_time: float,
        world_state: WorldState,
        command: TaskCommand,
        residual: np.ndarray | None = None,
    ) -> RobotAction:
        action = self.base.compute_action(
            fsm_state=fsm_state,
            phase_time=phase_time,
            world_state=world_state,
            command=command,
        )
        if residual is None or not action.target_positions:
            return action

        reference = np.asarray(action.target_positions, dtype=np.float64)
        corrected = apply_residual(reference, residual, max_residual=self.max_residual)
        return RobotAction(
            action_id=f"{action.action_id}-residual",
            timestamp=action.timestamp,
            action_type=action.action_type,
            joint_names=list(action.joint_names or world_state.joint_names),
            target_positions=corrected.tolist(),
            target_velocities=list(action.target_velocities or [0.0] * len(corrected)),
            target_torques=list(action.target_torques or []),
            duration=action.duration,
            kick_leg=action.kick_leg,
            kick_direction_deg=action.kick_direction_deg,
            kick_strength=action.kick_strength,
            status=action.status,
        )

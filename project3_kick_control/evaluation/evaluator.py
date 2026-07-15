"""EvaluationLog generation from world-state history."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from common.interfaces import EvaluationLog, TaskCommand, WorldState
from project3_kick_control.evaluation.metrics import (
    ball_peak_height,
    chip_loft_success,
    ball_crossed_goal_mouth,
    direction_error_deg,
    effective_contact,
    fell_within_post_contact_window,
    first_contact_index,
    horizontal_distance,
    is_goal_scored,
    maximum_ball_speed,
    maximum_ball_z_speed,
    recovery_time,
    robot_fell,
    success_grades,
)


class Evaluator:
    """Convert state history and context into an EvaluationLog."""

    def __init__(self, config: dict[str, Any], config_path: str | Path) -> None:
        self.config = config
        self.config_path = str(config_path)

    def evaluate(
        self,
        *,
        history: list[WorldState],
        command: TaskCommand,
        seed: int,
        execution_time: float,
        experiment_id: str,
        fsm_history: list[dict[str, Any]] | None = None,
        failure_stage: str = "",
        failure_reason: str = "",
        exception: Exception | None = None,
    ) -> EvaluationLog:
        """Generate an EvaluationLog, preserving failures when possible."""

        initial = history[0] if history else self._fallback_state()
        final = history[-1] if history else initial
        contact_index = first_contact_index(history, float(self.config["ball"]["minimum_contact_speed"]))
        metric_start = contact_index or 0
        max_speed = maximum_ball_speed(history, start_index=metric_start)
        max_z_speed = maximum_ball_z_speed(history, start_index=metric_start)
        peak_height = ball_peak_height(history, start_index=metric_start)
        ball_distance = horizontal_distance(initial.ball_position, final.ball_position)
        direction_error = direction_error_deg(history)
        contact_ok = effective_contact(max_speed, ball_distance, self.config)
        scored = ball_crossed_goal_mouth(history) if history else is_goal_scored(final)
        fell = any(robot_fell(state, self.config["evaluation"]) for state in history) if history else False
        fell_post_contact = fell_within_post_contact_window(history, contact_index, self.config["evaluation"])
        chip_ok = chip_loft_success(
            max_z_speed=max_z_speed,
            peak_height=peak_height,
            fell_within_window=fell_post_contact,
            config=self.config,
        )
        recovery = recovery_time(history, contact_index, self.config["evaluation"])
        exception_type = type(exception).__name__ if exception else ""
        grades = success_grades(
            contact_success=contact_ok,
            direction_error=direction_error,
            scored=scored,
            fell=fell,
            recovery=recovery,
            exception_type=exception_type,
            config=self.config,
            chip_success=chip_ok,
        )

        stage = failure_stage
        reason = failure_reason
        if exception is not None:
            stage = stage or "EVALUATION_CONTEXT"
            reason = reason or "exception"
        elif not contact_ok:
            stage = stage or "CONTACT"
            reason = reason or "no_effective_contact"
        elif fell:
            stage = stage or "RECOVER"
            reason = reason or "robot_fell"
        elif not chip_ok:
            stage = stage or "CONTACT"
            reason = reason or "chip_loft_insufficient"

        return EvaluationLog(
            experiment_id=experiment_id,
            command_id=command.command_id,
            seed=seed,
            config_path=self.config_path,
            start_time=initial.timestamp,
            end_time=final.timestamp,
            execution_time=execution_time,
            initial_ball_position=list(initial.ball_position),
            final_ball_position=list(final.ball_position),
            maximum_ball_speed=max_speed,
            ball_distance=ball_distance,
            direction_error_deg=direction_error,
            effective_contact=contact_ok,
            scored=scored,
            robot_fell=fell,
            recovery_time=recovery,
            success=grades.to_dict(),
            failure_stage=stage,
            failure_reason=reason,
            state_history=self._state_history_summary(history, fsm_history or []),
            exception_type=exception_type,
            exception_message=str(exception) if exception else "",
            maximum_ball_z_speed=max_z_speed,
            ball_peak_height=peak_height,
        )

    def _state_history_summary(
        self, history: list[WorldState], fsm_history: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        world_stride = max(1, len(history) // 20 or 1)
        return [{"type": "fsm", **item} for item in fsm_history] + [
            {
                "type": "world",
                "time": state.timestamp,
                "step_index": state.step_index,
                "ball_position": state.ball_position,
                "ball_velocity": state.ball_velocity,
                "simulation_status": str(state.simulation_status),
            }
            for state in history[::world_stride]
        ]

    def _fallback_state(self) -> WorldState:
        return WorldState(
            timestamp=0.0,
            step_index=0,
            joint_names=["joint_00"],
            joint_positions=[0.0],
            joint_velocities=[0.0],
            joint_torques=[0.0],
            torso_position=[0.0, 0.0, 0.75],
            torso_orientation=[1.0, 0.0, 0.0, 0.0],
            torso_linear_velocity=[0.0, 0.0, 0.0],
            torso_angular_velocity=[0.0, 0.0, 0.0],
            left_foot_contact=True,
            right_foot_contact=True,
            ball_position=list(self.config["ball"]["initial_position"]),
            ball_velocity=[0.0, 0.0, 0.0],
            goal_position=list(self.config["goal"]["center"]),
            goal_width=float(self.config["goal"]["width"]),
            goal_height=float(self.config["goal"]["height"]),
            field_bounds=[-1.0, 4.0, -2.0, 2.0],
            simulation_status="FAILED",
        )

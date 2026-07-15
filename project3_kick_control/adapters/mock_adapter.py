"""Adapter that runs one flat-kick trial in the Mock environment."""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import Any

from common.interfaces import EvaluationLog, TaskCommand, WorldState
from project3_kick_control.control.kick_aim import resolve_kick_direction_deg
from project3_kick_control.control.kick_controller import KickController
from project3_kick_control.control.kick_fsm import KickStateMachine
from project3_kick_control.environment.mock_env import MockKickEnvironment
from project3_kick_control.evaluation.evaluator import Evaluator
from project3_kick_control.evaluation.metrics import direction_error_deg as compute_direction_error_deg
from project3_kick_control.evaluation.video_recorder import VideoOverlay, VideoRecorder, VideoRecordingResult


class MockAdapter:
    """Run a single command through `MockKickEnvironment` and build an EvaluationLog."""

    def __init__(self, config: dict[str, Any], config_path: str | Path) -> None:
        self.config = config
        self.config_path = str(config_path)
        self.last_video_result: VideoRecordingResult | None = None

    def run_kick(
        self,
        seed: int | None = None,
        *,
        experiment_id: str | None = None,
        config: dict[str, Any] | None = None,
        video_path: str | Path | None = None,
    ) -> EvaluationLog:
        """Run one Mock kick trial."""

        trial_config = config if config is not None else self.config
        trial_seed = int(seed if seed is not None else trial_config["experiment"]["seed"])
        exp_id = experiment_id or "mock-trial-0001"
        kick_direction = resolve_kick_direction_deg(trial_config, seed=trial_seed)
        env = MockKickEnvironment()
        evaluator = Evaluator(trial_config, self.config_path)
        wall_start = time.perf_counter()
        history: list[WorldState] = []
        fsm_history: list[dict[str, Any]] = []
        command = TaskCommand(
            command_id="cmd-mock-0001",
            timestamp=0.0,
            command_type="KICK",
            kick_leg=trial_config["kick"]["leg"],
            kick_direction_deg=kick_direction,
            kick_strength=float(trial_config["kick"]["strength"]),
            target_position=list(trial_config["goal"]["center"]),
            timeout=float(trial_config["simulation"]["max_duration"]),
            metadata={"environment": "mock"},
        )

        dt = float(trial_config["simulation"]["timestep"])
        record_video = bool(trial_config["simulation"].get("record_video", False))
        video_fps = float(trial_config["simulation"].get("video_fps", 20.0))
        frame_interval = max(1, int(round(1.0 / (video_fps * dt))))
        recorder: VideoRecorder | None = None
        fsm: KickStateMachine | None = None
        self.last_video_result = None

        if record_video:
            output_path = Path(video_path or f"outputs/videos/{exp_id}.mp4")
            recorder = VideoRecorder(output_path, fps=video_fps)

        try:
            state = env.reset(trial_config, trial_seed)
            history.append(state)
            fsm = KickStateMachine(trial_config)
            controller = KickController(trial_config)
            fsm.start(command)

            max_steps = int(float(trial_config["simulation"]["max_duration"]) / dt)
            for step_index in range(max_steps):
                fsm.update(state, dt)
                action = controller.compute_action(
                    fsm_state=fsm.state,
                    phase_time=fsm.state_elapsed,
                    world_state=state,
                    command=command,
                )
                env.apply_action(action)
                state = env.step(dt)
                history.append(state)

                if recorder is not None and step_index % frame_interval == 0:
                    self._write_video_frame(
                        recorder,
                        env,
                        history,
                        experiment_id=exp_id,
                        fsm_state=fsm.state,
                        command=command,
                        success_label="RUNNING",
                        failure_reason="",
                    )

                if fsm.is_terminal() or env.is_done():
                    break
            fsm_history = fsm.get_history()

            log = evaluator.evaluate(
                history=history,
                fsm_history=fsm_history,
                command=command,
                seed=trial_seed,
                execution_time=time.perf_counter() - wall_start,
                experiment_id=exp_id,
                failure_stage=fsm.failure_stage,
                failure_reason=fsm.failure_reason or env.failure_reason,
                exception=None,
            )
            if recorder is not None:
                self._write_video_frame(
                    recorder,
                    env,
                    history,
                    experiment_id=exp_id,
                    fsm_state=fsm.state,
                    command=command,
                    success_label="SUCCESS" if log.success["overall_success"] else "FAIL",
                    failure_reason=log.failure_reason,
                    ball_speed=log.maximum_ball_speed,
                    direction_error_deg=log.direction_error_deg,
                )
            return log
        except Exception as exc:
            log = evaluator.evaluate(
                history=history,
                fsm_history=fsm_history,
                command=command,
                seed=trial_seed,
                execution_time=time.perf_counter() - wall_start,
                experiment_id=exp_id,
                failure_stage="MOCK_ADAPTER",
                failure_reason="mock_adapter_exception",
                exception=exc,
            )
            if recorder is not None:
                self._write_video_frame(
                    recorder,
                    env,
                    history,
                    experiment_id=exp_id,
                    fsm_state=fsm.state if fsm is not None else "ERROR",
                    command=command,
                    success_label="FAIL",
                    failure_reason=log.failure_reason or "mock_adapter_exception",
                    ball_speed=log.maximum_ball_speed,
                    direction_error_deg=log.direction_error_deg,
                )
            return log
        finally:
            if recorder is not None:
                self.last_video_result = recorder.close()
            env.close()

    @staticmethod
    def _write_video_frame(
        recorder: VideoRecorder,
        env: MockKickEnvironment,
        history: list[WorldState],
        *,
        experiment_id: str,
        fsm_state: str,
        command: TaskCommand,
        success_label: str,
        failure_reason: str,
        ball_speed: float | None = None,
        direction_error_deg: float | None = None,
    ) -> None:
        frame = env.render_frame()
        if frame is None:
            return

        state = history[-1]
        speed = ball_speed
        if speed is None:
            speed = math.sqrt(sum(component * component for component in state.ball_velocity))
        dir_err = direction_error_deg if direction_error_deg is not None else compute_direction_error_deg(history)

        overlay = VideoOverlay(
            experiment_id=experiment_id,
            fsm_state=fsm_state,
            sim_time=state.timestamp,
            ball_speed=speed,
            direction_error_deg=dir_err,
            kick_strength=command.kick_strength,
            target_direction_deg=command.kick_direction_deg,
            success_label=success_label,
            failure_reason=failure_reason,
        )
        recorder.write_frame(frame, overlay)

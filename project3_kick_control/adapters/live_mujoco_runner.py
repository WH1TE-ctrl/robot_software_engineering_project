"""Headless MuJoCo kick loop for live viewer and IDE debugging."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import mujoco

from common.config_loader import load_config
from common.interfaces import EvaluationLog, TaskCommand, WorldState
from project3_kick_control.control.kick_aim import resolve_kick_direction_deg
from project3_kick_control.control.kick_controller import KickController
from project3_kick_control.control.kick_fsm import KickStateMachine
from project3_kick_control.control.t1_kick_controller import T1KickController
from project3_kick_control.environment.mujoco_env import MujocoKickEnvironment
from project3_kick_control.environment.t1_scene import is_booster_t1_config
from project3_kick_control.evaluation.evaluator import Evaluator


class LiveMujocoRunner:
    """Drive one MuJoCo kick trial step-by-step (for passive viewer sync)."""

    def __init__(self, config_path: str | Path, *, seed: int | None = None) -> None:
        path = Path(config_path)
        if not path.is_absolute():
            repo_root = Path(__file__).resolve().parents[2]
            path = repo_root / path
        self.config_path = path
        self.config = load_config(self.config_path)
        self.seed = int(seed if seed is not None else self.config["experiment"]["seed"])
        self.dt = float(self.config["simulation"]["timestep"])
        self.env = MujocoKickEnvironment()
        self.evaluator = Evaluator(self.config, self.config_path)
        self.history: list[WorldState] = []
        self.fsm: KickStateMachine | None = None
        self.controller: KickController | T1KickController | None = None
        self.command: TaskCommand | None = None
        self.state: WorldState | None = None
        self._wall_start = 0.0
        self._started = False
        self._finished = False

    @property
    def model(self) -> mujoco.MjModel:
        if self.env.model is None:
            raise RuntimeError("MuJoCo model is not initialized; call start() first.")
        return self.env.model

    @property
    def data(self) -> mujoco.MjData:
        if self.env.data is None:
            raise RuntimeError("MuJoCo data is not initialized; call start() first.")
        return self.env.data

    @property
    def finished(self) -> bool:
        return self._finished

    @property
    def sim_time(self) -> float:
        return float(self.state.timestamp if self.state is not None else 0.0)

    @property
    def fsm_state(self) -> str:
        return self.fsm.state.value if self.fsm is not None else "UNINITIALIZED"

    def start(self) -> WorldState:
        """Reset environment and begin the kick FSM."""

        self._wall_start = time.perf_counter()
        self.state = self.env.reset(self.config, self.seed)
        self.history = [self.state]
        self.fsm = KickStateMachine(self.config)
        self.controller = (
            T1KickController(self.config)
            if is_booster_t1_config(self.config)
            else KickController(self.config)
        )
        kick = self.config["kick"]
        kick_direction = resolve_kick_direction_deg(self.config, seed=self.seed)
        self.command = TaskCommand(
            command_id="cmd-live-viewer",
            timestamp=0.0,
            command_type="KICK",
            kick_leg=str(kick["leg"]),
            kick_direction_deg=kick_direction,
            kick_strength=float(kick["strength"]),
            target_position=list(self.config["goal"]["center"]),
            timeout=float(self.config["simulation"]["max_duration"]),
            metadata={"environment": "mujoco", "mode": "live_viewer"},
        )
        assert self.fsm is not None and self.controller is not None
        self.fsm.start(self.command)
        if isinstance(self.controller, T1KickController):
            self.controller.reset(self.state)
        self._started = True
        self._finished = False
        return self.state

    def tick(self) -> bool:
        """Advance one control step. Returns False when the episode should stop."""

        if not self._started or self._finished:
            return False
        assert self.fsm is not None and self.controller is not None and self.command is not None
        assert self.state is not None

        self.fsm.update(self.state, self.dt)
        action = self.controller.compute_action(
            fsm_state=self.fsm.state,
            phase_time=self.fsm.state_elapsed,
            world_state=self.state,
            command=self.command,
        )
        self.env.apply_action(action)
        self.state = self.env.step(self.dt)
        if isinstance(self.controller, T1KickController) and self.env.contact_happened and not self.controller.post_contact_armed():
            self.controller.begin_post_contact_retract(self.state, self.command)
        self.history.append(self.state)

        if self.fsm.is_terminal() or self.env.is_done():
            self._finished = True
            return False
        return True

    def run_headless(self, *, max_sim_time: float | None = None) -> EvaluationLog:
        """Run without a viewer until terminal, done, or max_sim_time."""

        if not self._started:
            self.start()
        limit = max_sim_time if max_sim_time is not None else float(self.config["simulation"]["max_duration"])
        while self.sim_time < limit and self.tick():
            pass
        return self.finalize()

    def finalize(self) -> EvaluationLog:
        """Build EvaluationLog from accumulated history."""

        assert self.fsm is not None and self.command is not None
        fsm_history = self.fsm.get_history()
        return self.evaluator.evaluate(
            history=self.history,
            fsm_history=fsm_history,
            command=self.command,
            seed=self.seed,
            execution_time=time.perf_counter() - self._wall_start,
            experiment_id="live-viewer",
            failure_stage=self.fsm.failure_stage,
            failure_reason=self.fsm.failure_reason or self.env.failure_reason,
            exception=None,
        )

    def overlay_lines(self) -> list[str]:
        """Return status lines for optional console overlay."""

        if self.state is None or self.command is None:
            return []
        speed = sum(v * v for v in self.state.ball_velocity) ** 0.5
        return [
            f"FSM: {self.fsm_state}",
            f"t={self.sim_time:.2f}s  ball_speed={speed:.2f} m/s",
            f"kick strength={self.command.kick_strength:.2f}  dir={self.command.kick_direction_deg:.1f}°",
            f"ball=({self.state.ball_position[0]:.2f}, {self.state.ball_position[1]:.2f}, {self.state.ball_position[2]:.2f})",
        ]

    def close(self) -> None:
        self.env.close()

    def __enter__(self) -> LiveMujocoRunner:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

"""Gymnasium wrapper: rule reference trajectory + bounded residual actions."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from common.config_loader import load_config
from common.interfaces import TaskCommand
from project3_kick_control.control.kick_fsm import TIMING_KEYS, KickState, KickStateMachine
from project3_kick_control.control.residual_kick_controller import ResidualKickController
from project3_kick_control.environment.mock_env import MockKickEnvironment
from project3_kick_control.rl.residual_policy import ResidualPolicy, ZeroResidualPolicy
from project3_kick_control.rl.reward import KickRewardComputer, RewardBreakdown


try:
    import gymnasium as gym
    from gymnasium import spaces
except ImportError:  # pragma: no cover - optional dependency
    gym = None
    spaces = None

if gym is not None:
    _GymEnvBase = gym.Env
else:

    class _GymEnvBase:  # type: ignore[no-redef]
        """Placeholder when gymnasium is not installed."""


PHASE_INDEX = {
    "PREPARE": 0,
    "SHIFT_WEIGHT": 1,
    "LIFT_LEG": 2,
    "BACK_SWING": 3,
    "FORWARD_SWING": 4,
    "CONTACT": 5,
    "RETRACT": 6,
    "RECOVER": 7,
}


@dataclass
class EpisodeStats:
    """Collected metrics for evaluation curves."""

    total_reward: float = 0.0
    steps: int = 0
    contact: bool = False
    robot_fell: bool = False
    final_ball_x: float = 0.0
    reward_history: list[float] = field(default_factory=list)
    history: list = field(default_factory=list)
    fsm_history: list[dict] = field(default_factory=list)


class ResidualKickGymEnv(_GymEnvBase):
    """Mock residual-kick environment compatible with Gymnasium and SB3.

    The policy outputs normalized residuals in [-1, 1] for each controlled joint.
    A rule-based ``KickController`` still provides the reference trajectory.
    """

    metadata = {"render_modes": []}

    def __init__(
        self,
        config: dict[str, Any],
        *,
        config_path: str | Path | None = None,
        seed: int | None = None,
    ) -> None:
        if gym is None or spaces is None:
            raise ImportError(
                "gymnasium is required for RL environments. "
                "Install with: pip install -r requirements-rl.txt"
            )

        super().__init__()
        self.config = config
        self.config_path = str(config_path or "project3_kick_control/configs/residual_kick.yaml")
        self._base_seed = int(seed if seed is not None else config["experiment"]["seed"])
        self._episode_index = 0

        self.env = MockKickEnvironment()
        self.fsm = KickStateMachine(config)
        self.controller = ResidualKickController(config)
        self.reward_computer = KickRewardComputer(config)
        self.command = self._build_command()
        self.stats = EpisodeStats()

        self.action_dim = len(self._joint_names())
        rl_cfg = config.get("rl", {})
        self.max_residual = float(rl_cfg.get("max_residual", 0.08))
        obs_dim = 8 + self.action_dim * 2 + 3 + 3 + 2 + 1

        self.observation_space = spaces.Box(
            low=-np.inf,
            high=np.inf,
            shape=(obs_dim,),
            dtype=np.float64,
        )
        self.action_space = spaces.Box(
            low=-1.0,
            high=1.0,
            shape=(self.action_dim,),
            dtype=np.float64,
        )

        self._state = self.env.reset(self._trial_config(self._base_seed), self._base_seed)
        self._dt = float(config["simulation"]["timestep"])

    def _joint_names(self) -> list[str]:
        prepare = self.config.get("keyframes", {}).get("PREPARE", {})
        return list(prepare.get("joint_positions", {}).keys())

    def _build_command(self) -> TaskCommand:
        kick = self.config["kick"]
        return TaskCommand(
            command_id="cmd-residual-kick",
            timestamp=0.0,
            command_type="KICK",
            kick_leg=str(kick["leg"]),
            kick_direction_deg=float(kick["direction_deg"]),
            kick_strength=float(kick["strength"]),
            target_position=list(self.config["goal"]["center"]),
            timeout=float(self.config["simulation"]["max_duration"]),
            metadata={"environment": "mock", "mode": "residual_rl"},
        )

    def _trial_config(self, seed: int) -> dict[str, Any]:
        import copy

        trial = copy.deepcopy(self.config)
        trial["experiment"]["seed"] = seed

        rl_cfg = trial.get("rl", {})
        noise_xy = float(rl_cfg.get("ball_position_noise_xy", 0.0))
        if noise_xy > 0.0:
            rng = np.random.default_rng(seed)
            ball = list(trial["ball"]["initial_position"])
            ball[0] += float(rng.uniform(-noise_xy, noise_xy))
            ball[1] += float(rng.uniform(-noise_xy, noise_xy))
            trial["ball"]["initial_position"] = ball
        return trial

    def reset(self, *, seed: int | None = None, options: dict[str, Any] | None = None):
        if seed is not None:
            self._episode_index = int(seed)
        episode_seed = self._base_seed + self._episode_index
        self._episode_index += 1

        trial_config = self._trial_config(episode_seed)
        self._state = self.env.reset(trial_config, episode_seed)
        self.fsm = KickStateMachine(self.config)
        self.controller.reset(self._state)
        self.fsm.start(self.command)
        self.reward_computer.reset(self._state)
        self.stats = EpisodeStats()
        observation = self._build_observation()
        info = {"episode_seed": episode_seed}
        self.stats.history.append(self._state)
        return observation, info

    def step(self, action: np.ndarray):
        self.fsm.update(self._state, self._dt)
        robot_action = self.controller.compute_action(
            fsm_state=self.fsm.state,
            phase_time=self.fsm.state_elapsed,
            world_state=self._state,
            command=self.command,
            residual=np.asarray(action, dtype=np.float64),
        )
        self.env.apply_action(robot_action)
        self._state = self.env.step(self._dt)

        breakdown = self.reward_computer.compute(
            state=self._state,
            fsm_state=self.fsm.state,
            contact_happened=self.env.contact_happened,
            robot_fell=self.env.robot_fell,
            done=self.env.is_done() or self.fsm.is_terminal(),
        )
        self.stats.total_reward += breakdown.total
        self.stats.steps += 1
        self.stats.reward_history.append(breakdown.total)
        self.stats.contact = self.env.contact_happened
        self.stats.robot_fell = self.env.robot_fell
        self.stats.final_ball_x = float(self._state.ball_position[0])
        self.stats.history.append(self._state)
        self.stats.fsm_history = self.fsm.get_history()

        terminated = self.env.is_done() or self.fsm.is_terminal()
        truncated = False
        observation = self._build_observation()
        info = {
            "reward_breakdown": breakdown,
            "fsm_state": self.fsm.state.value,
            "contact_happened": self.env.contact_happened,
        }
        return observation, breakdown.total, terminated, truncated, info

    def _build_observation(self) -> np.ndarray:
        phase = np.zeros(8, dtype=np.float64)
        phase[PHASE_INDEX.get(self.fsm.state.value, 7)] = 1.0

        joint_positions = np.asarray(self._state.joint_positions, dtype=np.float64)
        joint_velocities = np.asarray(self._state.joint_velocities, dtype=np.float64)
        ball = np.asarray(self._state.ball_position, dtype=np.float64)
        ball_vel = np.asarray(self._state.ball_velocity, dtype=np.float64)
        torso = np.asarray(self._state.torso_position, dtype=np.float64)
        ball_rel = ball - torso

        from project3_kick_control.control.balance_controller import quaternion_to_roll_pitch

        roll, pitch = quaternion_to_roll_pitch(self._state.torso_orientation)
        timing_key = TIMING_KEYS.get(self.fsm.state)
        duration = float(self.config.get("timing", {}).get(timing_key, 0.5)) if timing_key else 0.5
        phase_progress = min(float(self.fsm.state_elapsed) / max(duration, 1e-6), 1.0)

        return np.concatenate(
            [
                phase,
                joint_positions,
                joint_velocities,
                ball_rel,
                ball_vel,
                np.array([roll, pitch], dtype=np.float64),
                np.array([phase_progress], dtype=np.float64),
            ]
        )

    def close(self) -> None:
        self.env.close()


def make_residual_env(
    config_path: str | Path,
    *,
    seed: int | None = None,
) -> ResidualKickGymEnv:
    """Factory used by training and evaluation scripts."""

    config = load_config(config_path)
    return ResidualKickGymEnv(config, config_path=config_path, seed=seed)


def run_policy_episode(
    env: ResidualKickGymEnv,
    policy: ResidualPolicy,
    *,
    seed: int,
) -> EpisodeStats:
    """Run one episode and return stats including world-state history."""

    observation, _ = env.reset(seed=seed)
    terminated = False
    while not terminated:
        action = policy.predict(observation, deterministic=True)
        observation, _reward, terminated, _truncated, _info = env.step(action)
    return env.stats


def run_rule_only_episode(config_path: str | Path, *, seed: int = 42) -> EpisodeStats:
    """Run one episode with zero residual (baseline rule controller)."""

    env = make_residual_env(config_path, seed=seed)
    policy = ZeroResidualPolicy(action_dim=env.action_dim)
    stats = run_policy_episode(env, policy, seed=seed)
    env.close()
    return stats

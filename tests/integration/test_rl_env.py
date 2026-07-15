"""Integration tests for residual RL environment (optional gymnasium dependency)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "residual_kick.yaml"

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("gymnasium") is None,
    reason="gymnasium not installed",
)


def test_rule_only_episode_completes() -> None:
    from project3_kick_control.rl.env_wrapper import run_rule_only_episode

    stats = run_rule_only_episode(CONFIG, seed=42)
    assert stats.steps > 0
    assert stats.total_reward != 0.0


def test_env_reset_step_shape() -> None:
    from project3_kick_control.rl.env_wrapper import make_residual_env
    from project3_kick_control.rl.residual_policy import ZeroResidualPolicy

    env = make_residual_env(CONFIG, seed=42)
    policy = ZeroResidualPolicy(action_dim=env.action_dim)
    observation, _info = env.reset(seed=42)
    assert observation.shape == env.observation_space.shape

    terminated = False
    steps = 0
    while not terminated and steps < 5000:
        action = policy.predict(observation)
        observation, reward, terminated, _truncated, _info = env.step(action)
        assert observation.shape == env.observation_space.shape
        assert isinstance(reward, float)
        steps += 1

    assert steps > 0
    env.close()

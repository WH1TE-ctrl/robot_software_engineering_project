"""Residual policy helpers for rule-reference + RL kick control."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np


def clip_residual(delta: np.ndarray, limit: float) -> np.ndarray:
    """Clip each residual joint delta to ``[-limit, limit]``."""

    return np.clip(np.asarray(delta, dtype=np.float64), -limit, limit)


class ResidualPolicy(Protocol):
    """Predict bounded joint residual deltas from an observation vector."""

    def predict(self, observation: np.ndarray, *, deterministic: bool = True) -> np.ndarray:
        """Return a residual vector with the same length as the action space."""


@dataclass
class ZeroResidualPolicy:
    """Baseline policy that adds no residual (rule-only control)."""

    action_dim: int

    def predict(self, observation: np.ndarray, *, deterministic: bool = True) -> np.ndarray:
        return np.zeros(self.action_dim, dtype=np.float64)


@dataclass
class LoadedSB3Policy:
    """Wrapper around a stable-baselines3 saved policy."""

    model: object
    action_dim: int

    @classmethod
    def from_path(cls, path: str | Path, *, action_dim: int) -> LoadedSB3Policy:
        try:
            from stable_baselines3 import PPO
        except ImportError as exc:
            raise ImportError(
                "stable-baselines3 is required to load RL policies. "
                "Install with: pip install -r requirements-rl.txt"
            ) from exc
        return cls(model=PPO.load(str(path)), action_dim=action_dim)

    def predict(self, observation: np.ndarray, *, deterministic: bool = True) -> np.ndarray:
        action, _ = self.model.predict(observation, deterministic=deterministic)
        return np.asarray(action, dtype=np.float64).reshape(-1)


def apply_residual(
    reference: np.ndarray,
    residual_normalized: np.ndarray,
    *,
    max_residual: float,
) -> np.ndarray:
    """Convert normalized actions in [-1, 1] to clipped joint deltas."""

    delta = clip_residual(residual_normalized * max_residual, max_residual)
    return np.asarray(reference, dtype=np.float64) + delta

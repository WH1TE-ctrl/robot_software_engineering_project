"""Residual reinforcement-learning extensions (phase 16 challenge features)."""

from project3_kick_control.rl.residual_policy import ResidualPolicy, ZeroResidualPolicy, apply_residual, clip_residual
from project3_kick_control.rl.reward import KickRewardComputer, RewardBreakdown

__all__ = [
    "ResidualPolicy",
    "ZeroResidualPolicy",
    "apply_residual",
    "clip_residual",
    "KickRewardComputer",
    "RewardBreakdown",
]

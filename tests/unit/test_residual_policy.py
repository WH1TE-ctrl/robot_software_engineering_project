"""Unit tests for residual policy clipping and application."""

from __future__ import annotations

import numpy as np

from project3_kick_control.rl.residual_policy import ZeroResidualPolicy, apply_residual, clip_residual


def test_clip_residual_limits_delta() -> None:
    delta = clip_residual(np.array([2.0, -2.0, 0.1]), 0.08)
    assert np.allclose(delta, [0.08, -0.08, 0.08])


def test_apply_residual_adds_to_reference() -> None:
    reference = np.array([0.1, 0.2, 0.3])
    result = apply_residual(reference, np.array([1.0, -1.0, 0.0]), max_residual=0.05)
    assert np.allclose(result, [0.15, 0.15, 0.3])


def test_zero_residual_policy_returns_zeros() -> None:
    policy = ZeroResidualPolicy(action_dim=6)
    action = policy.predict(np.zeros(10))
    assert action.shape == (6,)
    assert np.allclose(action, 0.0)

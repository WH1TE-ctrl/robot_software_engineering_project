"""Unit tests for quintic trajectory planning."""

from __future__ import annotations

import numpy as np
import pytest

from common.exceptions import ControlError
from project3_kick_control.control.trajectory import QuinticTrajectoryPlanner, quintic_trajectory


def test_scalar_boundary_conditions() -> None:
    planner = QuinticTrajectoryPlanner()

    start = planner.evaluate(0.0, 1.0, 0.2, -0.1, 0.0, 0.0, T=2.0, t=0.0)
    end = planner.evaluate(0.0, 1.0, 0.2, -0.1, 0.0, 0.0, T=2.0, t=2.0)

    assert start.position == pytest.approx(0.0)
    assert start.velocity == pytest.approx(0.2)
    assert start.acceleration == pytest.approx(0.0)
    assert end.position == pytest.approx(1.0)
    assert end.velocity == pytest.approx(-0.1)
    assert end.acceleration == pytest.approx(0.0)


def test_scalar_midpoint_is_finite() -> None:
    point = quintic_trajectory(0.0, 1.0, 0.0, 0.0, 0.0, 0.0, T=1.0, t=0.5)

    assert point.position == pytest.approx(0.5)
    assert np.isfinite(point.velocity)
    assert np.isfinite(point.acceleration)


def test_vector_trajectory_with_lists() -> None:
    point = quintic_trajectory(
        [0.0, 1.0],
        [1.0, 3.0],
        [0.0, 0.0],
        [0.0, 0.0],
        [0.0, 0.0],
        [0.0, 0.0],
        T=1.0,
        t=1.0,
    )

    np.testing.assert_allclose(point.position, np.array([1.0, 3.0]))
    np.testing.assert_allclose(point.velocity, np.array([0.0, 0.0]))
    np.testing.assert_allclose(point.acceleration, np.array([0.0, 0.0]), atol=1e-12)


def test_vector_trajectory_with_numpy_arrays() -> None:
    q0 = np.array([0.0, -1.0, 2.0])
    qf = np.array([1.0, 0.0, 3.0])
    zeros = np.zeros(3)

    point = quintic_trajectory(q0, qf, zeros, zeros, zeros, zeros, T=2.0, t=1.0)

    assert isinstance(point.position, np.ndarray)
    assert point.position.shape == (3,)
    np.testing.assert_allclose(point.position, np.array([0.5, -0.5, 2.5]))


def test_time_before_start_returns_start_state() -> None:
    point = quintic_trajectory(0.0, 10.0, 1.0, 2.0, 3.0, 4.0, T=1.0, t=-0.5)

    assert point.position == pytest.approx(0.0)
    assert point.velocity == pytest.approx(1.0)
    assert point.acceleration == pytest.approx(3.0)


def test_time_after_end_returns_end_state() -> None:
    point = quintic_trajectory(0.0, 10.0, 1.0, 2.0, 3.0, 4.0, T=1.0, t=2.0)

    assert point.position == pytest.approx(10.0)
    assert point.velocity == pytest.approx(2.0)
    assert point.acceleration == pytest.approx(4.0)


def test_rejects_non_positive_duration() -> None:
    with pytest.raises(ControlError, match="T must be positive"):
        quintic_trajectory(0.0, 1.0, 0.0, 0.0, 0.0, 0.0, T=0.0, t=0.0)


def test_rejects_nan_input() -> None:
    with pytest.raises(ControlError, match="NaN or infinity"):
        quintic_trajectory(float("nan"), 1.0, 0.0, 0.0, 0.0, 0.0, T=1.0, t=0.0)


def test_rejects_infinite_time() -> None:
    with pytest.raises(ControlError, match="t must be finite"):
        quintic_trajectory(0.0, 1.0, 0.0, 0.0, 0.0, 0.0, T=1.0, t=float("inf"))


def test_rejects_shape_mismatch() -> None:
    with pytest.raises(ControlError, match="shapes must match"):
        quintic_trajectory(
            [0.0, 1.0],
            [1.0],
            [0.0, 0.0],
            [0.0, 0.0],
            [0.0, 0.0],
            [0.0, 0.0],
            T=1.0,
            t=0.5,
        )

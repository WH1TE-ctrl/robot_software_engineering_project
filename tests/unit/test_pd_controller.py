"""Unit tests for the stage-8 PD controller."""

from __future__ import annotations

import numpy as np
import pytest

from common.config_loader import load_config
from common.exceptions import ControlError
from project3_kick_control.control.pd_controller import PDController, compute_pd_torque


def test_scalar_pd_formula_without_clipping() -> None:
    result = compute_pd_torque(
        q_desired=1.0,
        q=0.5,
        dq_desired=0.2,
        dq=-0.1,
        kp=10.0,
        kd=2.0,
        torque_limits=100.0,
    )

    assert result.torque == pytest.approx(5.6)
    assert result.unclipped_torque == pytest.approx(5.6)
    assert result.clipped is False
    assert result.clipped_indices == []


def test_vector_pd_formula_with_per_joint_gains() -> None:
    result = compute_pd_torque(
        q_desired=np.array([1.0, -1.0, 0.5]),
        q=np.array([0.0, -0.5, 0.0]),
        dq_desired=np.array([0.0, 0.2, -0.2]),
        dq=np.array([0.0, -0.1, 0.1]),
        kp=np.array([10.0, 20.0, 30.0]),
        kd=np.array([1.0, 2.0, 3.0]),
        torque_limits=np.array([100.0, 100.0, 100.0]),
    )

    np.testing.assert_allclose(result.torque, np.array([10.0, -9.4, 14.1]))
    assert result.clipped is False


def test_torque_clipping_records_indices() -> None:
    result = compute_pd_torque(
        q_desired=[10.0, -10.0, 0.1],
        q=[0.0, 0.0, 0.0],
        dq_desired=[0.0, 0.0, 0.0],
        dq=[0.0, 0.0, 0.0],
        kp=[10.0, 10.0, 10.0],
        kd=[0.0, 0.0, 0.0],
        torque_limits=[50.0, 40.0, 10.0],
    )

    np.testing.assert_allclose(result.unclipped_torque, np.array([100.0, -100.0, 1.0]))
    np.testing.assert_allclose(result.torque, np.array([50.0, -40.0, 1.0]))
    assert result.clipped is True
    assert result.clipped_indices == [0, 1]


def test_rejects_shape_mismatch_to_prevent_broadcasting() -> None:
    with pytest.raises(ControlError, match="shapes must match"):
        compute_pd_torque(
            q_desired=[1.0, 2.0],
            q=[0.0],
            dq_desired=[0.0, 0.0],
            dq=[0.0, 0.0],
            kp=[10.0, 10.0],
            kd=[1.0, 1.0],
            torque_limits=[100.0, 100.0],
        )


def test_rejects_nan_input() -> None:
    with pytest.raises(ControlError, match="NaN or infinity"):
        compute_pd_torque(
            q_desired=float("nan"),
            q=0.0,
            dq_desired=0.0,
            dq=0.0,
            kp=10.0,
            kd=1.0,
            torque_limits=100.0,
        )


def test_rejects_infinite_input() -> None:
    with pytest.raises(ControlError, match="NaN or infinity"):
        compute_pd_torque(
            q_desired=1.0,
            q=0.0,
            dq_desired=0.0,
            dq=0.0,
            kp=float("inf"),
            kd=1.0,
            torque_limits=100.0,
        )


def test_rejects_negative_gain() -> None:
    with pytest.raises(ControlError, match="kp must be non-negative"):
        compute_pd_torque(
            q_desired=1.0,
            q=0.0,
            dq_desired=0.0,
            dq=0.0,
            kp=-1.0,
            kd=1.0,
            torque_limits=100.0,
        )


def test_rejects_negative_damping() -> None:
    with pytest.raises(ControlError, match="kd must be non-negative"):
        compute_pd_torque(
            q_desired=1.0,
            q=0.0,
            dq_desired=0.0,
            dq=0.0,
            kp=1.0,
            kd=-1.0,
            torque_limits=100.0,
        )


def test_rejects_non_positive_torque_limit() -> None:
    with pytest.raises(ControlError, match="torque_limits must be positive"):
        compute_pd_torque(
            q_desired=1.0,
            q=0.0,
            dq_desired=0.0,
            dq=0.0,
            kp=1.0,
            kd=1.0,
            torque_limits=0.0,
        )


def test_from_config_accepts_default_config() -> None:
    config = load_config("project3_kick_control/configs/default_kick.yaml")

    controller = PDController.from_config(config)

    assert isinstance(controller, PDController)

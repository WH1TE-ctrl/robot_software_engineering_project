"""Quintic polynomial trajectory planning utilities."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from common.exceptions import ControlError


@dataclass(frozen=True)
class TrajectoryPoint:
    """Position, velocity, and acceleration at one trajectory time."""

    position: float | np.ndarray
    velocity: float | np.ndarray
    acceleration: float | np.ndarray


class QuinticTrajectoryPlanner:
    """Evaluate fifth-order polynomial trajectories.

    The trajectory has the form:

    q(t) = a0 + a1*t + a2*t^2 + a3*t^3 + a4*t^4 + a5*t^5

    Boundary conditions are position, velocity, and acceleration at `t=0`
    and `t=T`.
    """

    def evaluate(
        self,
        q0: float | list[float] | np.ndarray,
        qf: float | list[float] | np.ndarray,
        dq0: float | list[float] | np.ndarray,
        dqf: float | list[float] | np.ndarray,
        ddq0: float | list[float] | np.ndarray,
        ddqf: float | list[float] | np.ndarray,
        T: float,
        t: float,
    ) -> TrajectoryPoint:
        """Evaluate a scalar or vector quintic trajectory."""

        self._validate_time(T, t)
        arrays = self._as_arrays(q0, qf, dq0, dqf, ddq0, ddqf)
        q0_a, qf_a, dq0_a, dqf_a, ddq0_a, ddqf_a = arrays
        self._validate_shapes(arrays)

        if t <= 0.0:
            return self._point(q0_a, dq0_a, ddq0_a, scalar=np.isscalar(q0))
        if t >= T:
            return self._point(qf_a, dqf_a, ddqf_a, scalar=np.isscalar(q0))

        a0 = q0_a
        a1 = dq0_a
        a2 = ddq0_a / 2.0

        matrix = np.array(
            [
                [T**3, T**4, T**5],
                [3.0 * T**2, 4.0 * T**3, 5.0 * T**4],
                [6.0 * T, 12.0 * T**2, 20.0 * T**3],
            ],
            dtype=float,
        )
        rhs = np.stack(
            [
                qf_a - (a0 + a1 * T + a2 * T**2),
                dqf_a - (a1 + 2.0 * a2 * T),
                ddqf_a - (2.0 * a2),
            ],
            axis=0,
        )
        a3, a4, a5 = np.linalg.solve(matrix, rhs)

        q = a0 + a1 * t + a2 * t**2 + a3 * t**3 + a4 * t**4 + a5 * t**5
        dq = a1 + 2.0 * a2 * t + 3.0 * a3 * t**2 + 4.0 * a4 * t**3 + 5.0 * a5 * t**4
        ddq = 2.0 * a2 + 6.0 * a3 * t + 12.0 * a4 * t**2 + 20.0 * a5 * t**3

        return self._point(q, dq, ddq, scalar=np.isscalar(q0))

    def _validate_time(self, T: float, t: float) -> None:
        if not isinstance(T, int | float) or isinstance(T, bool):
            raise ControlError("T must be a number")
        if not isinstance(t, int | float) or isinstance(t, bool):
            raise ControlError("t must be a number")
        if not np.isfinite(T):
            raise ControlError("T must be finite")
        if not np.isfinite(t):
            raise ControlError("t must be finite")
        if T <= 0.0:
            raise ControlError(f"T must be positive, got {T}")

    def _as_arrays(self, *values: Any) -> tuple[np.ndarray, ...]:
        arrays = tuple(np.asarray(value, dtype=float) for value in values)
        for index, array in enumerate(arrays):
            if not np.all(np.isfinite(array)):
                raise ControlError(f"trajectory input {index} contains NaN or infinity")
        return arrays

    def _validate_shapes(self, arrays: tuple[np.ndarray, ...]) -> None:
        shapes = [array.shape for array in arrays]
        if len(set(shapes)) != 1:
            raise ControlError(f"trajectory input shapes must match, got {shapes}")

    def _point(
        self,
        position: np.ndarray,
        velocity: np.ndarray,
        acceleration: np.ndarray,
        *,
        scalar: bool,
    ) -> TrajectoryPoint:
        if scalar:
            return TrajectoryPoint(
                position=float(np.asarray(position)),
                velocity=float(np.asarray(velocity)),
                acceleration=float(np.asarray(acceleration)),
            )
        return TrajectoryPoint(
            position=np.asarray(position, dtype=float),
            velocity=np.asarray(velocity, dtype=float),
            acceleration=np.asarray(acceleration, dtype=float),
        )


def quintic_trajectory(
    q0: float | list[float] | np.ndarray,
    qf: float | list[float] | np.ndarray,
    dq0: float | list[float] | np.ndarray,
    dqf: float | list[float] | np.ndarray,
    ddq0: float | list[float] | np.ndarray,
    ddqf: float | list[float] | np.ndarray,
    T: float,
    t: float,
) -> TrajectoryPoint:
    """Convenience function for evaluating a quintic trajectory."""

    return QuinticTrajectoryPlanner().evaluate(q0, qf, dq0, dqf, ddq0, ddqf, T, t)

"""Joint-space PD controller with safety clipping."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from common.exceptions import ControlError


@dataclass(frozen=True)
class PDControlResult:
    """PD controller output and clipping diagnostics."""

    torque: float | np.ndarray
    unclipped_torque: float | np.ndarray
    clipped: bool
    clipped_indices: list[int]


class PDController:
    """Compute joint torques using a proportional-derivative control law.

    Formula:

    tau = Kp * (q_desired - q) + Kd * (dq_desired - dq)

    The controller validates shapes explicitly to avoid accidental NumPy
    broadcasting, rejects NaN/inf inputs, and clips output torques to configured
    limits.
    """

    def compute(
        self,
        q_desired: float | list[float] | np.ndarray,
        q: float | list[float] | np.ndarray,
        dq_desired: float | list[float] | np.ndarray,
        dq: float | list[float] | np.ndarray,
        kp: float | list[float] | np.ndarray,
        kd: float | list[float] | np.ndarray,
        torque_limits: float | list[float] | np.ndarray,
    ) -> PDControlResult:
        """Compute clipped PD torques."""

        scalar = np.isscalar(q_desired)
        arrays = self._as_arrays(q_desired, q, dq_desired, dq, kp, kd, torque_limits)
        q_desired_a, q_a, dq_desired_a, dq_a, kp_a, kd_a, limits_a = arrays
        self._validate_shapes(arrays)
        self._validate_non_negative(kp_a, "kp")
        self._validate_non_negative(kd_a, "kd")
        self._validate_positive(limits_a, "torque_limits")

        unclipped = kp_a * (q_desired_a - q_a) + kd_a * (dq_desired_a - dq_a)
        clipped = np.clip(unclipped, -limits_a, limits_a)
        clipped_mask = np.abs(unclipped - clipped) > 1e-12
        clipped_indices = np.flatnonzero(clipped_mask.reshape(-1)).astype(int).tolist()

        return PDControlResult(
            torque=self._restore_shape(clipped, scalar),
            unclipped_torque=self._restore_shape(unclipped, scalar),
            clipped=bool(np.any(clipped_mask)),
            clipped_indices=clipped_indices,
        )

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> "PDController":
        """Create a controller from a project config dictionary.

        The current PD controller is stateless; this factory exists so later
        stages can evolve per-joint gains without changing call sites.
        """

        if "pd" not in config or "default" not in config["pd"]:
            raise ControlError("config.pd.default is required")
        default = config["pd"]["default"]
        for key in ("kp", "kd", "maximum_torque"):
            if key not in default:
                raise ControlError(f"config.pd.default.{key} is required")
        return cls()

    def _as_arrays(self, *values: Any) -> tuple[np.ndarray, ...]:
        arrays = tuple(np.asarray(value, dtype=float) for value in values)
        for index, array in enumerate(arrays):
            if not np.all(np.isfinite(array)):
                raise ControlError(f"PD input {index} contains NaN or infinity")
        return arrays

    def _validate_shapes(self, arrays: tuple[np.ndarray, ...]) -> None:
        shapes = [array.shape for array in arrays]
        if len(set(shapes)) != 1:
            raise ControlError(f"PD input shapes must match exactly, got {shapes}")

    def _validate_non_negative(self, values: np.ndarray, field_name: str) -> None:
        if np.any(values < 0.0):
            raise ControlError(f"{field_name} must be non-negative")

    def _validate_positive(self, values: np.ndarray, field_name: str) -> None:
        if np.any(values <= 0.0):
            raise ControlError(f"{field_name} must be positive")

    def _restore_shape(self, value: np.ndarray, scalar: bool) -> float | np.ndarray:
        if scalar:
            return float(np.asarray(value))
        return np.asarray(value, dtype=float)


def compute_pd_torque(
    q_desired: float | list[float] | np.ndarray,
    q: float | list[float] | np.ndarray,
    dq_desired: float | list[float] | np.ndarray,
    dq: float | list[float] | np.ndarray,
    kp: float | list[float] | np.ndarray,
    kd: float | list[float] | np.ndarray,
    torque_limits: float | list[float] | np.ndarray,
) -> PDControlResult:
    """Convenience function for one-shot PD torque computation."""

    return PDController().compute(q_desired, q, dq_desired, dq, kp, kd, torque_limits)

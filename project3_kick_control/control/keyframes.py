"""Keyframe loading utilities for the rule-based kick controller."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from common.exceptions import ControlError
from common.validation import ensure_finite_number


@dataclass(frozen=True)
class Keyframe:
    """One named keyframe from the kick YAML configuration."""

    name: str
    duration: float
    joint_positions: dict[str, float]
    joint_velocities: dict[str, float]
    kp_scale: float
    kd_scale: float
    transition_type: str


class KeyframeLibrary:
    """Validated keyframe lookup table."""

    def __init__(self, keyframes: dict[str, Keyframe]) -> None:
        if not keyframes:
            raise ControlError("keyframes must not be empty")
        self._keyframes = dict(keyframes)

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> "KeyframeLibrary":
        """Load and validate keyframes from a normalized project config."""

        raw_keyframes = config.get("keyframes")
        if not isinstance(raw_keyframes, dict):
            raise ControlError("config.keyframes must be a mapping")

        keyframes: dict[str, Keyframe] = {}
        for name, raw in raw_keyframes.items():
            if not isinstance(name, str) or not name:
                raise ControlError("keyframe name must be a non-empty string")
            if not isinstance(raw, dict):
                raise ControlError(f"keyframes.{name} must be a mapping")

            keyframes[name] = Keyframe(
                name=name,
                duration=_positive_float(raw.get("duration"), f"keyframes.{name}.duration"),
                joint_positions=_float_mapping(
                    raw.get("joint_positions"), f"keyframes.{name}.joint_positions"
                ),
                joint_velocities=_float_mapping(
                    raw.get("joint_velocities"), f"keyframes.{name}.joint_velocities"
                ),
                kp_scale=_positive_float(raw.get("kp_scale"), f"keyframes.{name}.kp_scale"),
                kd_scale=_positive_float(raw.get("kd_scale"), f"keyframes.{name}.kd_scale"),
                transition_type=_string_value(
                    raw.get("transition_type"), f"keyframes.{name}.transition_type"
                ),
            )

        library = cls(keyframes)
        library._validate_joint_consistency()
        return library

    def get(self, name: str) -> Keyframe:
        """Return a keyframe by name."""

        try:
            return self._keyframes[name]
        except KeyError as exc:
            raise ControlError(f"Unknown keyframe: {name}") from exc

    def names(self) -> list[str]:
        """Return keyframe names in insertion order."""

        return list(self._keyframes)

    def joint_names(self) -> list[str]:
        """Return the joint order from the first keyframe."""

        first = next(iter(self._keyframes.values()))
        return list(first.joint_positions)

    def _validate_joint_consistency(self) -> None:
        expected = self.joint_names()
        expected_set = set(expected)
        for keyframe in self._keyframes.values():
            pos_names = list(keyframe.joint_positions)
            vel_names = list(keyframe.joint_velocities)
            if pos_names != expected:
                raise ControlError(
                    f"keyframes.{keyframe.name}.joint_positions must use joint order {expected}"
                )
            if set(vel_names) != expected_set:
                raise ControlError(
                    f"keyframes.{keyframe.name}.joint_velocities must match joint names"
                )


def _float_mapping(value: Any, field_name: str) -> dict[str, float]:
    if not isinstance(value, dict) or not value:
        raise ControlError(f"{field_name} must be a non-empty mapping")
    result: dict[str, float] = {}
    for key, item in value.items():
        if not isinstance(key, str) or not key:
            raise ControlError(f"{field_name} keys must be non-empty strings")
        ensure_finite_number(item, f"{field_name}.{key}")
        result[key] = float(item)
    return result


def _positive_float(value: Any, field_name: str) -> float:
    ensure_finite_number(value, field_name)
    numeric = float(value)
    if numeric <= 0.0:
        raise ControlError(f"{field_name} must be positive, got {numeric}")
    return numeric


def _string_value(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value:
        raise ControlError(f"{field_name} must be a non-empty string")
    return value

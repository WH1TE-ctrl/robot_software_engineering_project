"""Validation helpers for public interface dataclasses."""

from __future__ import annotations

import math
from collections.abc import Iterable
from enum import Enum
from typing import TypeVar

from common.exceptions import InterfaceValidationError

EnumT = TypeVar("EnumT", bound=Enum)


def ensure_finite_number(value: float | int, field_name: str) -> None:
    """Validate that a scalar value is finite."""

    if not isinstance(value, int | float) or isinstance(value, bool):
        raise InterfaceValidationError(f"{field_name} must be a number, got {type(value).__name__}")
    if not math.isfinite(float(value)):
        raise InterfaceValidationError(f"{field_name} must be finite, got {value!r}")


def ensure_non_negative(value: float | int, field_name: str) -> None:
    """Validate that a scalar value is finite and non-negative."""

    ensure_finite_number(value, field_name)
    if float(value) < 0.0:
        raise InterfaceValidationError(f"{field_name} must be non-negative, got {value!r}")


def ensure_positive(value: float | int, field_name: str) -> None:
    """Validate that a scalar value is finite and strictly positive."""

    ensure_finite_number(value, field_name)
    if float(value) <= 0.0:
        raise InterfaceValidationError(f"{field_name} must be positive, got {value!r}")


def ensure_float_list(
    values: Iterable[float | int],
    field_name: str,
    *,
    length: int | None = None,
) -> list[float]:
    """Return a validated list of finite floats."""

    if isinstance(values, str | bytes):
        raise InterfaceValidationError(f"{field_name} must be a numeric list, got string")

    try:
        result = [float(value) for value in values]
    except TypeError as exc:
        raise InterfaceValidationError(f"{field_name} must be iterable") from exc
    except ValueError as exc:
        raise InterfaceValidationError(f"{field_name} contains a non-numeric value") from exc

    if length is not None and len(result) != length:
        raise InterfaceValidationError(
            f"{field_name} must have length {length}, got {len(result)}"
        )

    for index, value in enumerate(result):
        ensure_finite_number(value, f"{field_name}[{index}]")

    return result


def ensure_string_list(values: Iterable[str], field_name: str) -> list[str]:
    """Return a validated list of strings."""

    if isinstance(values, str | bytes):
        raise InterfaceValidationError(f"{field_name} must be a list of strings, got string")

    try:
        result = list(values)
    except TypeError as exc:
        raise InterfaceValidationError(f"{field_name} must be iterable") from exc

    for index, value in enumerate(result):
        if not isinstance(value, str):
            raise InterfaceValidationError(
                f"{field_name}[{index}] must be str, got {type(value).__name__}"
            )
    return result


def ensure_matching_lengths(field_to_values: dict[str, list[object]]) -> None:
    """Validate that all provided lists have the same length."""

    lengths = {field_name: len(values) for field_name, values in field_to_values.items()}
    unique_lengths = set(lengths.values())
    if len(unique_lengths) > 1:
        raise InterfaceValidationError(f"List lengths must match, got {lengths}")


def ensure_enum(value: str | EnumT, enum_type: type[EnumT], field_name: str) -> EnumT:
    """Convert and validate a string enum value."""

    if isinstance(value, enum_type):
        return value

    try:
        return enum_type(value)
    except ValueError as exc:
        allowed = ", ".join(item.value for item in enum_type)
        raise InterfaceValidationError(
            f"{field_name} must be one of [{allowed}], got {value!r}"
        ) from exc


def ensure_range(
    value: float | int,
    field_name: str,
    *,
    minimum: float,
    maximum: float,
) -> None:
    """Validate that a finite number is within a closed range."""

    ensure_finite_number(value, field_name)
    numeric = float(value)
    if numeric < minimum or numeric > maximum:
        raise InterfaceValidationError(
            f"{field_name} must be in [{minimum}, {maximum}], got {value!r}"
        )


def ensure_optional_vector3(values: Iterable[float | int] | None, field_name: str) -> list[float]:
    """Validate a 3D vector or return an empty list for an omitted vector."""

    if values is None:
        return []
    result = ensure_float_list(values, field_name)
    if len(result) not in (0, 3):
        raise InterfaceValidationError(f"{field_name} must have length 0 or 3, got {len(result)}")
    return result

"""Unit tests for shared validation helpers."""

from __future__ import annotations

import pytest

from common.enums import ActionType
from common.exceptions import InterfaceValidationError
from common.validation import (
    ensure_enum,
    ensure_float_list,
    ensure_matching_lengths,
    ensure_optional_vector3,
    ensure_positive,
    ensure_range,
    ensure_string_list,
)


def test_ensure_float_list_converts_numbers() -> None:
    assert ensure_float_list([1, 2.5], "values") == [1.0, 2.5]


def test_ensure_float_list_rejects_bad_length() -> None:
    with pytest.raises(InterfaceValidationError, match="length 3"):
        ensure_float_list([1.0, 2.0], "vector", length=3)


def test_ensure_float_list_rejects_string() -> None:
    with pytest.raises(InterfaceValidationError, match="numeric list"):
        ensure_float_list("bad", "values")


def test_ensure_string_list_rejects_non_string_item() -> None:
    with pytest.raises(InterfaceValidationError, match="must be str"):
        ensure_string_list(["ok", 1], "names")


def test_ensure_matching_lengths_rejects_mismatch() -> None:
    with pytest.raises(InterfaceValidationError, match="List lengths"):
        ensure_matching_lengths({"a": [1], "b": [1, 2]})


def test_ensure_enum_converts_string() -> None:
    assert ensure_enum("KICK", ActionType, "action_type") is ActionType.KICK


def test_ensure_enum_rejects_unknown_value() -> None:
    with pytest.raises(InterfaceValidationError, match="action_type"):
        ensure_enum("BAD", ActionType, "action_type")


def test_ensure_range_accepts_closed_bounds() -> None:
    ensure_range(0.0, "strength", minimum=0.0, maximum=1.0)
    ensure_range(1.0, "strength", minimum=0.0, maximum=1.0)


def test_ensure_range_rejects_out_of_range() -> None:
    with pytest.raises(InterfaceValidationError, match="strength"):
        ensure_range(1.1, "strength", minimum=0.0, maximum=1.0)


def test_ensure_positive_rejects_zero() -> None:
    with pytest.raises(InterfaceValidationError, match="positive"):
        ensure_positive(0.0, "timeout")


def test_ensure_optional_vector3_accepts_empty_or_vector() -> None:
    assert ensure_optional_vector3(None, "target_position") == []
    assert ensure_optional_vector3([], "target_position") == []
    assert ensure_optional_vector3([1.0, 2.0, 3.0], "target_position") == [1.0, 2.0, 3.0]


def test_ensure_optional_vector3_rejects_length_two() -> None:
    with pytest.raises(InterfaceValidationError, match="length 0 or 3"):
        ensure_optional_vector3([1.0, 2.0], "target_position")

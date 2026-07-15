"""Unit tests for keyframe loading."""

from __future__ import annotations

from pathlib import Path

import pytest

from common.config_loader import load_config
from common.exceptions import ControlError
from project3_kick_control.control.keyframes import KeyframeLibrary

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "default_kick.yaml"


def test_keyframe_library_loads_default_config() -> None:
    config = load_config(DEFAULT_CONFIG)
    library = KeyframeLibrary.from_config(config)

    assert "PREPARE" in library.names()
    assert "CONTACT" in library.names()
    assert library.get("FORWARD_SWING").duration == pytest.approx(0.2)
    assert library.joint_names() == ["joint_00", "joint_01", "joint_02", "joint_03", "joint_04", "joint_05"]


def test_keyframe_unknown_name_raises() -> None:
    config = load_config(DEFAULT_CONFIG)
    library = KeyframeLibrary.from_config(config)

    with pytest.raises(ControlError, match="Unknown keyframe"):
        library.get("UNKNOWN")


def test_keyframe_rejects_missing_mapping() -> None:
    config = load_config(DEFAULT_CONFIG)
    config["keyframes"]["PREPARE"]["joint_positions"] = {}

    with pytest.raises(ControlError, match="joint_positions"):
        KeyframeLibrary.from_config(config)


def test_keyframe_rejects_inconsistent_joint_order() -> None:
    config = load_config(DEFAULT_CONFIG)
    config["keyframes"]["SHIFT_WEIGHT"]["joint_positions"] = {
        "joint_01": 0.0,
        "joint_00": 0.0,
        "joint_02": 0.0,
        "joint_03": 0.0,
        "joint_04": 0.0,
        "joint_05": 0.0,
    }

    with pytest.raises(ControlError, match="joint order"):
        KeyframeLibrary.from_config(config)

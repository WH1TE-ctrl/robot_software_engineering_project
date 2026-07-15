"""Unit tests for stage-4 YAML configuration loading."""

from __future__ import annotations

from pathlib import Path

import pytest

from common.config_loader import ConfigLoader, deep_merge, load_config
from common.exceptions import ConfigError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "project3_kick_control" / "configs"


def test_load_default_kick_config() -> None:
    config = load_config(CONFIG_DIR / "default_kick.yaml")

    assert config["interface"]["version"] == "1.0"
    assert config["simulation"]["environment"] == "mock"
    assert config["kick"]["leg"] == "right"
    assert config["kick"]["strength"] == 0.7
    assert config["ball"]["initial_position"] == [0.35, -0.08, 0.11]
    assert "FORWARD_SWING" in config["keyframes"]


def test_load_partial_strong_config_merges_defaults() -> None:
    config = load_config(CONFIG_DIR / "strong_kick.yaml")

    assert config["experiment"]["name"] == "strong_flat_kick"
    assert config["kick"]["strength"] == 0.95
    assert config["simulation"]["timestep"] == 0.002
    assert config["keyframes"]["PREPARE"]["transition_type"] == "quintic"
    assert config["keyframes"]["FORWARD_SWING"]["duration"] == 0.16


def test_load_left_kick_config() -> None:
    config = load_config(CONFIG_DIR / "left_kick.yaml")

    assert config["kick"]["leg"] == "left"
    assert config["ball"]["initial_position"] == [0.35, 0.08, 0.11]
    assert config["keyframes"]["SHIFT_WEIGHT"]["joint_positions"]["joint_00"] == 0.08


def test_load_batch_config() -> None:
    config = load_config(CONFIG_DIR / "batch_test.yaml")

    assert config["batch"]["trials"] == 30
    assert config["simulation"]["record_video"] is False


def test_deep_merge_does_not_mutate_inputs() -> None:
    defaults = {"a": {"b": 1, "c": 2}}
    overrides = {"a": {"b": 3}}

    merged = deep_merge(defaults, overrides)

    assert merged == {"a": {"b": 3, "c": 2}}
    assert defaults == {"a": {"b": 1, "c": 2}}
    assert overrides == {"a": {"b": 3}}


def test_missing_config_file_raises() -> None:
    with pytest.raises(ConfigError, match="does not exist"):
        load_config(CONFIG_DIR / "missing.yaml")


def test_invalid_yaml_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text("experiment: [unterminated\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="Failed to parse YAML"):
        load_config(path)


def test_invalid_strength_range_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad_strength.yaml"
    path.write_text(
        """
kick:
  strength: 1.5
""",
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="kick.strength"):
        load_config(path)


def test_invalid_environment_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad_env.yaml"
    path.write_text(
        """
simulation:
  environment: real_robot
""",
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="simulation.environment"):
        load_config(path)


def test_invalid_joint_mapping_path_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad_path.yaml"
    path.write_text(
        """
robot:
  joint_mapping_path: missing_mapping.yaml
""",
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="joint_mapping_path"):
        load_config(path)


def test_validate_rejects_missing_top_level_section() -> None:
    with pytest.raises(ConfigError, match="Missing required top-level section"):
        ConfigLoader().validate({"experiment": {}})


def test_validate_rejects_bad_keyframe_duration() -> None:
    config = load_config(CONFIG_DIR / "default_kick.yaml")
    config["keyframes"]["PREPARE"]["duration"] = -0.1

    with pytest.raises(ConfigError, match="keyframes.PREPARE.duration"):
        ConfigLoader().validate(config, config_path=CONFIG_DIR / "default_kick.yaml")

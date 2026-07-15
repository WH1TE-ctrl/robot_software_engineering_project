"""YAML configuration loading and validation utilities."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

from common.exceptions import ConfigError
from common.validation import ensure_float_list

DEFAULT_CONFIG: dict[str, Any] = {
    "experiment": {"name": "default_flat_kick", "seed": 42},
    "interface": {"version": "1.0"},
    "simulation": {
        "timestep": 0.002,
        "control_frequency": 200,
        "max_duration": 8.0,
        "render": False,
        "record_video": True,
        "environment": "mock",
    },
    "robot": {
        "model_path": "",
        "joint_mapping_path": "project3_kick_control/configs/joint_mapping.example.yaml",
        "initial_pose": "stand",
    },
    "kick": {"leg": "right", "direction_deg": 0.0, "strength": 0.7},
    "ball": {"initial_position": [0.35, -0.08, 0.11], "minimum_contact_speed": 0.1},
    "goal": {"center": [3.0, 0.0, 0.5], "width": 1.5, "height": 1.0},
    "timing": {
        "prepare": 0.6,
        "shift_weight": 0.5,
        "lift_leg": 0.35,
        "back_swing": 0.25,
        "forward_swing": 0.2,
        "contact": 0.1,
        "retract": 0.35,
        "recover": 0.8,
    },
    "pd": {"default": {"kp": 80.0, "kd": 4.0, "maximum_torque": 100.0}},
    "balance": {
        "enabled": True,
        "roll_kp": 0.2,
        "roll_kd": 0.02,
        "pitch_kp": 0.2,
        "pitch_kd": 0.02,
        "maximum_correction": 0.15,
        "enabled_phases": ["SHIFT_WEIGHT", "LIFT_LEG", "BACK_SWING", "FORWARD_SWING", "RECOVER"],
    },
    "evaluation": {
        "minimum_ball_distance": 0.5,
        "direction_tolerance_deg": 20.0,
        "torso_min_height": 0.55,
        "maximum_roll_deg": 35.0,
        "maximum_pitch_deg": 35.0,
        "stable_roll_deg": 8.0,
        "stable_pitch_deg": 8.0,
        "stable_angular_velocity": 0.3,
        "stable_duration": 1.0,
    },
    "mock": {
        "success_probability": 0.9,
        "contact_noise_std": 0.02,
        "direction_noise_deg": 5.0,
        "speed_noise_std": 0.1,
        "fall_probability": 0.05,
        "failure_mode": "none",
        "ball_friction": 0.08,
    },
    "batch": {
        "trials": 30,
        "seed_start": 42,
        "ball_position_noise_xy": 0.03,
        "joint_position_noise": 0.01,
        "torso_orientation_noise_deg": 1.0,
    },
    "keyframes": {
        "PREPARE": {
            "duration": 0.6,
            "joint_positions": {
                "joint_00": 0.0,
                "joint_01": 0.0,
                "joint_02": 0.0,
                "joint_03": 0.0,
                "joint_04": 0.0,
                "joint_05": 0.0,
            },
            "joint_velocities": {
                "joint_00": 0.0,
                "joint_01": 0.0,
                "joint_02": 0.0,
                "joint_03": 0.0,
                "joint_04": 0.0,
                "joint_05": 0.0,
            },
            "kp_scale": 1.0,
            "kd_scale": 1.0,
            "transition_type": "quintic",
        },
        "SHIFT_WEIGHT": {
            "duration": 0.5,
            "joint_positions": {
                "joint_00": -0.08,
                "joint_01": 0.10,
                "joint_02": 0.0,
                "joint_03": 0.0,
                "joint_04": 0.0,
                "joint_05": 0.0,
            },
            "joint_velocities": {
                "joint_00": 0.0,
                "joint_01": 0.0,
                "joint_02": 0.0,
                "joint_03": 0.0,
                "joint_04": 0.0,
                "joint_05": 0.0,
            },
            "kp_scale": 1.0,
            "kd_scale": 1.0,
            "transition_type": "quintic",
        },
        "LIFT_LEG": {
            "duration": 0.35,
            "joint_positions": {
                "joint_00": -0.10,
                "joint_01": 0.12,
                "joint_02": 0.25,
                "joint_03": -0.55,
                "joint_04": 0.25,
                "joint_05": 0.0,
            },
            "joint_velocities": {
                "joint_00": 0.0,
                "joint_01": 0.0,
                "joint_02": 0.0,
                "joint_03": 0.0,
                "joint_04": 0.0,
                "joint_05": 0.0,
            },
            "kp_scale": 1.0,
            "kd_scale": 1.0,
            "transition_type": "quintic",
        },
        "BACK_SWING": {
            "duration": 0.25,
            "joint_positions": {
                "joint_00": -0.10,
                "joint_01": 0.12,
                "joint_02": -0.20,
                "joint_03": -0.45,
                "joint_04": 0.20,
                "joint_05": 0.0,
            },
            "joint_velocities": {
                "joint_00": 0.0,
                "joint_01": 0.0,
                "joint_02": 0.0,
                "joint_03": 0.0,
                "joint_04": 0.0,
                "joint_05": 0.0,
            },
            "kp_scale": 1.1,
            "kd_scale": 1.0,
            "transition_type": "quintic",
        },
        "FORWARD_SWING": {
            "duration": 0.2,
            "joint_positions": {
                "joint_00": -0.08,
                "joint_01": 0.10,
                "joint_02": 0.45,
                "joint_03": -0.10,
                "joint_04": -0.10,
                "joint_05": 0.0,
            },
            "joint_velocities": {
                "joint_00": 0.0,
                "joint_01": 0.0,
                "joint_02": 1.2,
                "joint_03": 0.8,
                "joint_04": 0.4,
                "joint_05": 0.0,
            },
            "kp_scale": 1.2,
            "kd_scale": 1.0,
            "transition_type": "quintic",
        },
        "CONTACT": {
            "duration": 0.1,
            "joint_positions": {
                "joint_00": -0.08,
                "joint_01": 0.10,
                "joint_02": 0.50,
                "joint_03": -0.05,
                "joint_04": -0.10,
                "joint_05": 0.0,
            },
            "joint_velocities": {
                "joint_00": 0.0,
                "joint_01": 0.0,
                "joint_02": 1.0,
                "joint_03": 0.5,
                "joint_04": 0.2,
                "joint_05": 0.0,
            },
            "kp_scale": 1.2,
            "kd_scale": 1.0,
            "transition_type": "hold",
        },
        "RETRACT": {
            "duration": 0.35,
            "joint_positions": {
                "joint_00": -0.10,
                "joint_01": 0.12,
                "joint_02": 0.10,
                "joint_03": -0.35,
                "joint_04": 0.15,
                "joint_05": 0.0,
            },
            "joint_velocities": {
                "joint_00": 0.0,
                "joint_01": 0.0,
                "joint_02": 0.0,
                "joint_03": 0.0,
                "joint_04": 0.0,
                "joint_05": 0.0,
            },
            "kp_scale": 1.0,
            "kd_scale": 1.0,
            "transition_type": "quintic",
        },
        "RECOVER": {
            "duration": 0.8,
            "joint_positions": {
                "joint_00": 0.0,
                "joint_01": 0.0,
                "joint_02": 0.0,
                "joint_03": 0.0,
                "joint_04": 0.0,
                "joint_05": 0.0,
            },
            "joint_velocities": {
                "joint_00": 0.0,
                "joint_01": 0.0,
                "joint_02": 0.0,
                "joint_03": 0.0,
                "joint_04": 0.0,
                "joint_05": 0.0,
            },
            "kp_scale": 1.0,
            "kd_scale": 1.0,
            "transition_type": "quintic",
        },
    },
}

REQUIRED_TOP_LEVEL = (
    "experiment",
    "interface",
    "simulation",
    "robot",
    "kick",
    "ball",
    "goal",
    "timing",
    "pd",
    "balance",
    "evaluation",
    "mock",
    "keyframes",
)

REQUIRED_KEYFRAMES = (
    "PREPARE",
    "SHIFT_WEIGHT",
    "LIFT_LEG",
    "BACK_SWING",
    "FORWARD_SWING",
    "CONTACT",
    "RETRACT",
    "RECOVER",
)

KEYFRAME_FIELDS = (
    "duration",
    "joint_positions",
    "joint_velocities",
    "kp_scale",
    "kd_scale",
    "transition_type",
)


def deep_merge(defaults: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge dictionaries without mutating either input."""

    result = deepcopy(defaults)
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = deepcopy(value)
    return result


def load_config(path: str | Path) -> dict[str, Any]:
    """Load, normalize, and validate a project YAML configuration file."""

    return ConfigLoader().load(path)


class ConfigLoader:
    """Load YAML configs, apply defaults, and validate the stage-4 schema."""

    def load(self, path: str | Path) -> dict[str, Any]:
        """Load a YAML config file and return a validated dictionary."""

        config_path = Path(path)
        if not config_path.exists():
            raise ConfigError(f"Configuration file does not exist: {config_path}")
        if not config_path.is_file():
            raise ConfigError(f"Configuration path is not a file: {config_path}")

        try:
            raw = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise ConfigError(f"Failed to parse YAML file {config_path}: {exc}") from exc

        if raw is None:
            raw = {}
        if not isinstance(raw, dict):
            raise ConfigError(f"Configuration root must be a mapping: {config_path}")

        config = deep_merge(DEFAULT_CONFIG, raw)
        self.validate(config, config_path=config_path)
        return config

    def validate(self, config: dict[str, Any], *, config_path: str | Path | None = None) -> None:
        """Validate a normalized configuration dictionary."""

        if not isinstance(config, dict):
            raise ConfigError("Configuration must be a dictionary")
        self._require_top_level(config)
        self._validate_experiment(config["experiment"])
        self._validate_interface(config["interface"])
        self._validate_simulation(config["simulation"])
        self._validate_robot(config["robot"], Path(config_path) if config_path else None)
        self._validate_kick(config["kick"])
        self._validate_ball(config["ball"])
        self._validate_goal(config["goal"])
        self._validate_timing(config["timing"])
        self._validate_pd(config["pd"])
        self._validate_balance(config["balance"])
        self._validate_evaluation(config["evaluation"])
        self._validate_mock(config["mock"])
        self._validate_keyframes(config["keyframes"])
        if "batch" in config:
            self._validate_batch(config["batch"])

    def _require_top_level(self, config: dict[str, Any]) -> None:
        for key in REQUIRED_TOP_LEVEL:
            if key not in config:
                raise ConfigError(f"Missing required top-level section: {key}")
            if not isinstance(config[key], dict):
                raise ConfigError(f"Top-level section must be a mapping: {key}")

    def _validate_experiment(self, section: dict[str, Any]) -> None:
        self._require(section, "experiment", "name", str)
        self._require(section, "experiment", "seed", int)

    def _validate_interface(self, section: dict[str, Any]) -> None:
        self._require(section, "interface", "version", str)
        if section["version"] != "1.0":
            raise ConfigError("interface.version must be '1.0'")

    def _validate_simulation(self, section: dict[str, Any]) -> None:
        self._positive(section, "simulation", "timestep")
        self._positive(section, "simulation", "control_frequency")
        self._positive(section, "simulation", "max_duration")
        self._require(section, "simulation", "render", bool)
        self._require(section, "simulation", "record_video", bool)
        self._require(section, "simulation", "environment", str)
        if section["environment"] not in {"mock", "mujoco"}:
            raise ConfigError("simulation.environment must be 'mock' or 'mujoco'")

    def _validate_robot(self, section: dict[str, Any], config_path: Path | None) -> None:
        self._require(section, "robot", "model_path", str)
        self._require(section, "robot", "joint_mapping_path", str)
        self._require(section, "robot", "initial_pose", str)
        mapping_path = section["joint_mapping_path"]
        if not mapping_path:
            raise ConfigError("robot.joint_mapping_path must not be empty")
        if config_path is not None and not self._resolve_existing_path(mapping_path, config_path):
            raise ConfigError(f"robot.joint_mapping_path does not exist: {mapping_path}")

    def _validate_kick(self, section: dict[str, Any]) -> None:
        self._require(section, "kick", "leg", str)
        if section["leg"] not in {"left", "right"}:
            raise ConfigError("kick.leg must be 'left' or 'right'")
        self._number(section, "kick", "direction_deg")
        if not -180.0 <= float(section["direction_deg"]) <= 180.0:
            raise ConfigError("kick.direction_deg must be in [-180, 180]")
        self._range(section, "kick", "strength", 0.0, 1.0)
        mode = str(section.get("mode", "flat")).lower()
        if mode not in {"flat", "chip"}:
            raise ConfigError("kick.mode must be 'flat' or 'chip'")
        if "chip" in section:
            chip = section["chip"]
            if not isinstance(chip, dict):
                raise ConfigError("kick.chip must be a mapping")
            for key in (
                "target_loft_deg",
                "contact_foot_pitch_deg",
                "follow_through_height",
                "post_contact_z_boost",
                "impulse_scale",
            ):
                if key in chip:
                    self._number(chip, "kick.chip", key)
            if "impulse_scale" in chip and float(chip["impulse_scale"]) <= 0.0:
                raise ConfigError("kick.chip.impulse_scale must be positive")
            if "enabled" in chip and not isinstance(chip["enabled"], bool):
                raise ConfigError("kick.chip.enabled must be bool")
            if "target_loft_deg" in chip and not 0.0 <= float(chip["target_loft_deg"]) <= 80.0:
                raise ConfigError("kick.chip.target_loft_deg must be in [0, 80]")

    def _validate_ball(self, section: dict[str, Any]) -> None:
        try:
            ensure_float_list(section["initial_position"], "ball.initial_position", length=3)
        except KeyError as exc:
            raise ConfigError("Missing required field: ball.initial_position") from exc
        except Exception as exc:
            raise ConfigError(str(exc)) from exc
        self._non_negative(section, "ball", "minimum_contact_speed")

    def _validate_goal(self, section: dict[str, Any]) -> None:
        try:
            ensure_float_list(section["center"], "goal.center", length=3)
        except KeyError as exc:
            raise ConfigError("Missing required field: goal.center") from exc
        except Exception as exc:
            raise ConfigError(str(exc)) from exc
        self._positive(section, "goal", "width")
        self._positive(section, "goal", "height")

    def _validate_timing(self, section: dict[str, Any]) -> None:
        for key in DEFAULT_CONFIG["timing"]:
            self._positive(section, "timing", key)

    def _validate_pd(self, section: dict[str, Any]) -> None:
        if "default" not in section or not isinstance(section["default"], dict):
            raise ConfigError("Missing required mapping: pd.default")
        default = section["default"]
        self._positive(default, "pd.default", "kp")
        self._non_negative(default, "pd.default", "kd")
        self._positive(default, "pd.default", "maximum_torque")

    def _validate_balance(self, section: dict[str, Any]) -> None:
        self._require(section, "balance", "enabled", bool)
        for key in ("roll_kp", "roll_kd", "pitch_kp", "pitch_kd"):
            self._non_negative(section, "balance", key)
        self._positive(section, "balance", "maximum_correction")
        if "enabled_phases" in section and not isinstance(section["enabled_phases"], list):
            raise ConfigError("balance.enabled_phases must be a list")

    def _validate_evaluation(self, section: dict[str, Any]) -> None:
        for key in (
            "minimum_ball_distance",
            "direction_tolerance_deg",
            "torso_min_height",
            "maximum_roll_deg",
            "maximum_pitch_deg",
            "stable_roll_deg",
            "stable_pitch_deg",
            "stable_angular_velocity",
            "stable_duration",
        ):
            self._positive(section, "evaluation", key)
        for key in ("minimum_ball_z_speed", "minimum_peak_height", "post_contact_no_fall_sec"):
            if key in section:
                self._non_negative(section, "evaluation", key)

    def _validate_mock(self, section: dict[str, Any]) -> None:
        self._range(section, "mock", "success_probability", 0.0, 1.0)
        self._non_negative(section, "mock", "contact_noise_std")
        self._non_negative(section, "mock", "direction_noise_deg")
        self._non_negative(section, "mock", "speed_noise_std")
        self._range(section, "mock", "fall_probability", 0.0, 1.0)
        self._non_negative(section, "mock", "ball_friction")
        self._require(section, "mock", "failure_mode", str)

    def _validate_batch(self, section: dict[str, Any]) -> None:
        self._positive(section, "batch", "trials")
        self._require(section, "batch", "seed_start", int)
        for key in ("ball_position_noise_xy", "joint_position_noise", "torso_orientation_noise_deg"):
            self._non_negative(section, "batch", key)

    def _validate_keyframes(self, section: dict[str, Any]) -> None:
        for frame_name in REQUIRED_KEYFRAMES:
            if frame_name not in section or not isinstance(section[frame_name], dict):
                raise ConfigError(f"Missing required keyframe: {frame_name}")
            keyframe = section[frame_name]
            for field_name in KEYFRAME_FIELDS:
                if field_name not in keyframe:
                    raise ConfigError(f"Missing required field: keyframes.{frame_name}.{field_name}")
            self._positive(keyframe, f"keyframes.{frame_name}", "duration")
            self._require(keyframe, f"keyframes.{frame_name}", "joint_positions", dict)
            self._require(keyframe, f"keyframes.{frame_name}", "joint_velocities", dict)
            self._positive(keyframe, f"keyframes.{frame_name}", "kp_scale")
            self._positive(keyframe, f"keyframes.{frame_name}", "kd_scale")
            self._require(keyframe, f"keyframes.{frame_name}", "transition_type", str)

    def _resolve_existing_path(self, path_value: str, config_path: Path) -> Path | None:
        candidate = Path(path_value)
        if candidate.is_absolute() and candidate.exists():
            return candidate

        search_roots = [Path.cwd(), config_path.parent]
        if len(config_path.parents) >= 3:
            search_roots.append(config_path.parents[2])

        for root in search_roots:
            resolved = root / candidate
            if resolved.exists():
                return resolved
        return None

    def _require(
        self, section: dict[str, Any], section_name: str, field_name: str, expected_type: type
    ) -> None:
        if field_name not in section:
            raise ConfigError(f"Missing required field: {section_name}.{field_name}")
        value = section[field_name]
        if not isinstance(value, expected_type) or (
            expected_type is not bool and isinstance(value, bool)
        ):
            raise ConfigError(
                f"{section_name}.{field_name} must be {expected_type.__name__}, "
                f"got {type(value).__name__}"
            )

    def _number(self, section: dict[str, Any], section_name: str, field_name: str) -> None:
        self._require_number(section, section_name, field_name)

    def _positive(self, section: dict[str, Any], section_name: str, field_name: str) -> None:
        value = self._require_number(section, section_name, field_name)
        if value <= 0.0:
            raise ConfigError(f"{section_name}.{field_name} must be positive, got {value}")

    def _non_negative(self, section: dict[str, Any], section_name: str, field_name: str) -> None:
        value = self._require_number(section, section_name, field_name)
        if value < 0.0:
            raise ConfigError(f"{section_name}.{field_name} must be non-negative, got {value}")

    def _range(
        self,
        section: dict[str, Any],
        section_name: str,
        field_name: str,
        minimum: float,
        maximum: float,
    ) -> None:
        value = self._require_number(section, section_name, field_name)
        if value < minimum or value > maximum:
            raise ConfigError(
                f"{section_name}.{field_name} must be in [{minimum}, {maximum}], got {value}"
            )

    def _require_number(self, section: dict[str, Any], section_name: str, field_name: str) -> float:
        if field_name not in section:
            raise ConfigError(f"Missing required field: {section_name}.{field_name}")
        value = section[field_name]
        if not isinstance(value, int | float) or isinstance(value, bool):
            raise ConfigError(f"{section_name}.{field_name} must be a number")
        numeric = float(value)
        if numeric != numeric or numeric in (float("inf"), float("-inf")):
            raise ConfigError(f"{section_name}.{field_name} must be finite")
        return numeric

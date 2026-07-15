"""Public dataclass interfaces for the kick control system.

The interfaces in this module intentionally avoid MuJoCo-specific types so
controllers, environments, and evaluators can be tested independently.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

from common.enums import (
    ActionStatus,
    ActionType,
    KickLeg,
    SimulationStatus,
    TaskCommandType,
)
from common.exceptions import InterfaceValidationError
from common.validation import (
    ensure_enum,
    ensure_finite_number,
    ensure_float_list,
    ensure_matching_lengths,
    ensure_non_negative,
    ensure_optional_vector3,
    ensure_positive,
    ensure_range,
    ensure_string_list,
)

INTERFACE_VERSION = "1.0"


def _json_ready(value: Any) -> Any:
    """Convert dataclass dictionaries containing enums into JSON-ready values."""

    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {key: _json_ready(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_ready(item) for item in value]
    return value


def _loads_json(json_text: str) -> dict[str, Any]:
    """Load a JSON object and reject non-object payloads."""

    data = json.loads(json_text)
    if not isinstance(data, dict):
        raise InterfaceValidationError("JSON payload must be an object")
    return data


def _default_success() -> dict[str, bool]:
    """Return the default success-grade dictionary."""

    return {
        "contact_success": False,
        "direction_success": False,
        "goal_success": False,
        "stability_success": False,
        "overall_success": False,
    }


@dataclass
class WorldState:
    """World state emitted by Mock, MuJoCo, or future robot adapters."""

    timestamp: float
    step_index: int
    joint_names: list[str]
    joint_positions: list[float]
    joint_velocities: list[float]
    joint_torques: list[float]
    torso_position: list[float]
    torso_orientation: list[float]
    torso_linear_velocity: list[float]
    torso_angular_velocity: list[float]
    left_foot_contact: bool
    right_foot_contact: bool
    ball_position: list[float]
    ball_velocity: list[float]
    goal_position: list[float]
    goal_width: float
    goal_height: float
    field_bounds: list[float]
    simulation_status: SimulationStatus | str
    interface_version: str = INTERFACE_VERSION

    def __post_init__(self) -> None:
        self._validate()

    def _validate(self) -> None:
        if self.interface_version != INTERFACE_VERSION:
            raise InterfaceValidationError(
                f"Unsupported interface_version {self.interface_version!r}"
            )
        ensure_non_negative(self.timestamp, "timestamp")
        if not isinstance(self.step_index, int) or isinstance(self.step_index, bool):
            raise InterfaceValidationError("step_index must be an integer")
        if self.step_index < 0:
            raise InterfaceValidationError("step_index must be non-negative")

        self.joint_names = ensure_string_list(self.joint_names, "joint_names")
        self.joint_positions = ensure_float_list(self.joint_positions, "joint_positions")
        self.joint_velocities = ensure_float_list(self.joint_velocities, "joint_velocities")
        self.joint_torques = ensure_float_list(self.joint_torques, "joint_torques")
        ensure_matching_lengths(
            {
                "joint_names": self.joint_names,
                "joint_positions": self.joint_positions,
                "joint_velocities": self.joint_velocities,
                "joint_torques": self.joint_torques,
            }
        )

        self.torso_position = ensure_float_list(
            self.torso_position, "torso_position", length=3
        )
        self.torso_orientation = ensure_float_list(
            self.torso_orientation, "torso_orientation", length=4
        )
        self.torso_linear_velocity = ensure_float_list(
            self.torso_linear_velocity, "torso_linear_velocity", length=3
        )
        self.torso_angular_velocity = ensure_float_list(
            self.torso_angular_velocity, "torso_angular_velocity", length=3
        )
        self.ball_position = ensure_float_list(self.ball_position, "ball_position", length=3)
        self.ball_velocity = ensure_float_list(self.ball_velocity, "ball_velocity", length=3)
        self.goal_position = ensure_float_list(self.goal_position, "goal_position", length=3)
        ensure_positive(self.goal_width, "goal_width")
        ensure_positive(self.goal_height, "goal_height")
        self.field_bounds = ensure_float_list(self.field_bounds, "field_bounds", length=4)
        if self.field_bounds[0] >= self.field_bounds[1]:
            raise InterfaceValidationError("field_bounds x_min must be smaller than x_max")
        if self.field_bounds[2] >= self.field_bounds[3]:
            raise InterfaceValidationError("field_bounds y_min must be smaller than y_max")

        if not isinstance(self.left_foot_contact, bool):
            raise InterfaceValidationError("left_foot_contact must be bool")
        if not isinstance(self.right_foot_contact, bool):
            raise InterfaceValidationError("right_foot_contact must be bool")

        self.simulation_status = ensure_enum(
            self.simulation_status, SimulationStatus, "simulation_status"
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize the world state to a JSON-ready dictionary."""

        return _json_ready(asdict(self))

    def to_json(self) -> str:
        """Serialize the world state to JSON."""

        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WorldState":
        """Deserialize and validate a world state from a dictionary."""

        return cls(**data)

    @classmethod
    def from_json(cls, json_text: str) -> "WorldState":
        """Deserialize and validate a world state from JSON."""

        return cls.from_dict(_loads_json(json_text))


@dataclass
class RobotAction:
    """Action emitted by controllers and consumed by environment adapters."""

    action_id: str
    timestamp: float
    action_type: ActionType | str
    joint_names: list[str] = field(default_factory=list)
    target_positions: list[float] = field(default_factory=list)
    target_velocities: list[float] = field(default_factory=list)
    target_torques: list[float] = field(default_factory=list)
    duration: float = 0.0
    kick_leg: KickLeg | str = KickLeg.RIGHT
    kick_direction_deg: float = 0.0
    kick_strength: float = 0.7
    status: ActionStatus | str = ActionStatus.PENDING
    interface_version: str = INTERFACE_VERSION

    def __post_init__(self) -> None:
        self._validate()

    def _validate(self) -> None:
        if self.interface_version != INTERFACE_VERSION:
            raise InterfaceValidationError(
                f"Unsupported interface_version {self.interface_version!r}"
            )
        if not isinstance(self.action_id, str) or not self.action_id:
            raise InterfaceValidationError("action_id must be a non-empty string")
        ensure_non_negative(self.timestamp, "timestamp")
        self.action_type = ensure_enum(self.action_type, ActionType, "action_type")
        self.status = ensure_enum(self.status, ActionStatus, "status")
        self.kick_leg = ensure_enum(self.kick_leg, KickLeg, "kick_leg")
        ensure_non_negative(self.duration, "duration")
        ensure_range(
            self.kick_direction_deg,
            "kick_direction_deg",
            minimum=-180.0,
            maximum=180.0,
        )
        ensure_range(self.kick_strength, "kick_strength", minimum=0.0, maximum=1.0)

        self.joint_names = ensure_string_list(self.joint_names, "joint_names")
        self.target_positions = ensure_float_list(self.target_positions, "target_positions")
        self.target_velocities = ensure_float_list(self.target_velocities, "target_velocities")
        self.target_torques = ensure_float_list(self.target_torques, "target_torques")

        target_lengths = [
            len(values)
            for values in (self.target_positions, self.target_velocities, self.target_torques)
            if values
        ]
        if self.joint_names:
            for length in target_lengths:
                if length != len(self.joint_names):
                    raise InterfaceValidationError(
                        "Non-empty target arrays must match joint_names length"
                    )
        elif target_lengths:
            raise InterfaceValidationError("joint_names is required when target arrays are set")

    def to_dict(self) -> dict[str, Any]:
        """Serialize the action to a JSON-ready dictionary."""

        return _json_ready(asdict(self))

    def to_json(self) -> str:
        """Serialize the action to JSON."""

        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RobotAction":
        """Deserialize and validate an action from a dictionary."""

        return cls(**data)

    @classmethod
    def from_json(cls, json_text: str) -> "RobotAction":
        """Deserialize and validate an action from JSON."""

        return cls.from_dict(_loads_json(json_text))


@dataclass
class TaskCommand:
    """High-level task command accepted by the state machine."""

    command_id: str
    timestamp: float
    command_type: TaskCommandType | str
    kick_leg: KickLeg | str = KickLeg.RIGHT
    kick_direction_deg: float = 0.0
    kick_strength: float = 0.7
    target_position: list[float] = field(default_factory=list)
    timeout: float = 8.0
    metadata: dict[str, Any] = field(default_factory=dict)
    interface_version: str = INTERFACE_VERSION

    def __post_init__(self) -> None:
        self._validate()

    def _validate(self) -> None:
        if self.interface_version != INTERFACE_VERSION:
            raise InterfaceValidationError(
                f"Unsupported interface_version {self.interface_version!r}"
            )
        if not isinstance(self.command_id, str) or not self.command_id:
            raise InterfaceValidationError("command_id must be a non-empty string")
        ensure_non_negative(self.timestamp, "timestamp")
        self.command_type = ensure_enum(self.command_type, TaskCommandType, "command_type")
        self.kick_leg = ensure_enum(self.kick_leg, KickLeg, "kick_leg")
        ensure_range(
            self.kick_direction_deg,
            "kick_direction_deg",
            minimum=-180.0,
            maximum=180.0,
        )
        ensure_range(self.kick_strength, "kick_strength", minimum=0.0, maximum=1.0)
        ensure_positive(self.timeout, "timeout")
        self.target_position = ensure_optional_vector3(self.target_position, "target_position")
        if not isinstance(self.metadata, dict):
            raise InterfaceValidationError("metadata must be a dictionary")

    def to_dict(self) -> dict[str, Any]:
        """Serialize the command to a JSON-ready dictionary."""

        return _json_ready(asdict(self))

    def to_json(self) -> str:
        """Serialize the command to JSON."""

        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TaskCommand":
        """Deserialize and validate a command from a dictionary."""

        return cls(**data)

    @classmethod
    def from_json(cls, json_text: str) -> "TaskCommand":
        """Deserialize and validate a command from JSON."""

        return cls.from_dict(_loads_json(json_text))


@dataclass
class EvaluationLog:
    """Evaluation result for one experiment."""

    experiment_id: str
    command_id: str
    seed: int
    config_path: str
    start_time: float
    end_time: float
    execution_time: float
    initial_ball_position: list[float]
    final_ball_position: list[float]
    maximum_ball_speed: float
    ball_distance: float
    direction_error_deg: float
    effective_contact: bool
    scored: bool
    robot_fell: bool
    recovery_time: float | None = None
    success: dict[str, bool] = field(default_factory=_default_success)
    failure_stage: str = ""
    failure_reason: str = ""
    state_history: list[dict[str, Any]] = field(default_factory=list)
    exception_type: str = ""
    exception_message: str = ""
    interface_version: str = INTERFACE_VERSION
    maximum_ball_z_speed: float = 0.0
    ball_peak_height: float = 0.0

    def __post_init__(self) -> None:
        self._validate()

    def _validate(self) -> None:
        if self.interface_version != INTERFACE_VERSION:
            raise InterfaceValidationError(
                f"Unsupported interface_version {self.interface_version!r}"
            )
        for field_name in ("experiment_id", "command_id", "config_path"):
            value = getattr(self, field_name)
            if not isinstance(value, str):
                raise InterfaceValidationError(f"{field_name} must be a string")
        if not self.experiment_id:
            raise InterfaceValidationError("experiment_id must be non-empty")
        if not isinstance(self.seed, int) or isinstance(self.seed, bool):
            raise InterfaceValidationError("seed must be an integer")

        ensure_non_negative(self.start_time, "start_time")
        ensure_non_negative(self.end_time, "end_time")
        ensure_non_negative(self.execution_time, "execution_time")
        if self.end_time < self.start_time:
            raise InterfaceValidationError("end_time must be >= start_time")

        self.initial_ball_position = ensure_float_list(
            self.initial_ball_position, "initial_ball_position", length=3
        )
        self.final_ball_position = ensure_float_list(
            self.final_ball_position, "final_ball_position", length=3
        )
        ensure_non_negative(self.maximum_ball_speed, "maximum_ball_speed")
        ensure_non_negative(self.ball_distance, "ball_distance")
        ensure_non_negative(self.maximum_ball_z_speed, "maximum_ball_z_speed")
        ensure_non_negative(self.ball_peak_height, "ball_peak_height")
        ensure_range(self.direction_error_deg, "direction_error_deg", minimum=0.0, maximum=180.0)

        for field_name in ("effective_contact", "scored", "robot_fell"):
            if not isinstance(getattr(self, field_name), bool):
                raise InterfaceValidationError(f"{field_name} must be bool")

        if self.recovery_time is not None:
            ensure_non_negative(self.recovery_time, "recovery_time")

        required_success_keys = set(_default_success())
        if not isinstance(self.success, dict):
            raise InterfaceValidationError("success must be a dictionary")
        missing = required_success_keys - set(self.success)
        if missing:
            raise InterfaceValidationError(f"success missing keys: {sorted(missing)}")
        for key in required_success_keys:
            if not isinstance(self.success[key], bool):
                raise InterfaceValidationError(f"success[{key}] must be bool")

        for field_name in (
            "failure_stage",
            "failure_reason",
            "exception_type",
            "exception_message",
        ):
            if not isinstance(getattr(self, field_name), str):
                raise InterfaceValidationError(f"{field_name} must be a string")

        if not isinstance(self.state_history, list):
            raise InterfaceValidationError("state_history must be a list")
        for index, item in enumerate(self.state_history):
            if not isinstance(item, dict):
                raise InterfaceValidationError(f"state_history[{index}] must be a dictionary")

    def to_dict(self) -> dict[str, Any]:
        """Serialize the evaluation log to a JSON-ready dictionary."""

        return _json_ready(asdict(self))

    def to_json(self) -> str:
        """Serialize the evaluation log to JSON."""

        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "EvaluationLog":
        """Deserialize and validate an evaluation log from a dictionary."""

        return cls(**data)

    @classmethod
    def from_json(cls, json_text: str) -> "EvaluationLog":
        """Deserialize and validate an evaluation log from JSON."""

        return cls.from_dict(_loads_json(json_text))

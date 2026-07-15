"""Shared enum definitions for commands, actions, states, and simulation status."""

from __future__ import annotations

from enum import Enum


class StringEnum(str, Enum):
    """Enum base class that serializes naturally as a string."""

    def __str__(self) -> str:
        return self.value


class KickState(StringEnum):
    """Finite-state-machine states for the flat-kick task."""

    IDLE = "IDLE"
    PREPARE = "PREPARE"
    SHIFT_WEIGHT = "SHIFT_WEIGHT"
    LIFT_LEG = "LIFT_LEG"
    BACK_SWING = "BACK_SWING"
    FORWARD_SWING = "FORWARD_SWING"
    CONTACT = "CONTACT"
    RETRACT = "RETRACT"
    RECOVER = "RECOVER"
    STABLE = "STABLE"
    STOPPED = "STOPPED"
    FAILED = "FAILED"


class ActionType(StringEnum):
    """Robot action types accepted by environment adapters."""

    STAND = "STAND"
    MOVE = "MOVE"
    TURN = "TURN"
    KICK = "KICK"
    STOP = "STOP"
    RESET = "RESET"
    JOINT_POSITION = "JOINT_POSITION"
    JOINT_TORQUE = "JOINT_TORQUE"


class ActionStatus(StringEnum):
    """Lifecycle status for a robot action."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    STOPPED = "STOPPED"
    FAILED = "FAILED"


class TaskCommandType(StringEnum):
    """High-level task commands accepted by the kick state machine."""

    ENTER_FIELD = "ENTER_FIELD"
    FREE_KICK = "FREE_KICK"
    CORNER_KICK = "CORNER_KICK"
    THROW_IN = "THROW_IN"
    KICK = "KICK"
    STOP = "STOP"
    RESET = "RESET"


class SimulationStatus(StringEnum):
    """Environment execution status."""

    RUNNING = "RUNNING"
    STOPPED = "STOPPED"
    FAILED = "FAILED"
    FINISHED = "FINISHED"


class KickLeg(StringEnum):
    """Supported kicking legs."""

    LEFT = "left"
    RIGHT = "right"

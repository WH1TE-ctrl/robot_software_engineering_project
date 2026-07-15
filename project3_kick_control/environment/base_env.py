"""Abstract environment API shared by Mock and MuJoCo implementations."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from common.interfaces import RobotAction, WorldState


class BaseKickEnvironment(ABC):
    """Common environment contract for the kick-control pipeline."""

    @abstractmethod
    def reset(self, config: dict[str, Any], seed: int) -> WorldState:
        """Reset the environment and return the initial world state."""

    @abstractmethod
    def get_state(self) -> WorldState:
        """Return the latest world state."""

    @abstractmethod
    def apply_action(self, action: RobotAction) -> None:
        """Apply a robot action to the environment."""

    @abstractmethod
    def step(self, dt: float | None = None) -> WorldState:
        """Advance the environment by one simulation step."""

    @abstractmethod
    def is_done(self) -> bool:
        """Return whether the current episode has terminated."""

    @abstractmethod
    def render_frame(self) -> Any | None:
        """Return one render frame, or None when rendering is unavailable."""

    @abstractmethod
    def close(self) -> None:
        """Release environment resources."""

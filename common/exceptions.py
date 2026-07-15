"""Custom exception types used across the kick control project."""

from __future__ import annotations


class KickControlError(Exception):
    """Base exception for project-specific errors."""


class InterfaceValidationError(KickControlError, ValueError):
    """Raised when a public interface object fails validation."""


class ConfigError(KickControlError):
    """Raised when configuration loading or validation fails."""


class EnvironmentError(KickControlError):
    """Raised when Mock or MuJoCo environments fail."""


class ControlError(KickControlError):
    """Raised when controller computation or safety checks fail."""


class EvaluationError(KickControlError):
    """Raised when metrics or evaluation logs cannot be produced."""


class VideoRecordingError(KickControlError):
    """Raised when video recording fails without aborting the experiment."""

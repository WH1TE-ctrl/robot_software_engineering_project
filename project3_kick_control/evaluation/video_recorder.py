"""Off-screen MP4 video recording with overlay annotations."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from common.exceptions import VideoRecordingError

logger = logging.getLogger(__name__)


@dataclass
class VideoOverlay:
    """Text overlay fields displayed on each recorded frame."""

    experiment_id: str = ""
    fsm_state: str = ""
    sim_time: float = 0.0
    ball_speed: float = 0.0
    direction_error_deg: float = 0.0
    kick_strength: float = 0.0
    target_direction_deg: float = 0.0
    success_label: str = "RUNNING"
    failure_reason: str = ""
    ball_xyz: str = ""
    goal_status: str = ""


@dataclass
class VideoRecordingResult:
    """Outcome of one video recording session."""

    path: str
    frame_count: int = 0
    error: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class VideoRecorder:
    """Write annotated BGR frames to an MP4 file."""

    def __init__(
        self,
        path: str | Path,
        *,
        width: int = 640,
        height: int = 480,
        fps: float = 20.0,
    ) -> None:
        self.path = Path(path)
        self.width = width
        self.height = height
        self.fps = fps
        self.frame_count = 0
        self.error = ""
        self._writer: cv2.VideoWriter | None = None
        self._open_writer()

    def _open_writer(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(str(self.path), fourcc, self.fps, (self.width, self.height))
            if not writer.isOpened():
                raise VideoRecordingError(f"Failed to open video writer for {self.path}")
            self._writer = writer
        except Exception as exc:
            self.error = str(exc)
            self._writer = None
            logger.error("Video recording disabled: %s", exc)

    def write_frame(self, frame: np.ndarray, overlay: VideoOverlay | dict[str, Any]) -> None:
        """Write one annotated frame. Encoding errors are recorded, not raised."""

        if self._writer is None:
            return
        try:
            annotated = annotate_frame(frame, overlay, width=self.width, height=self.height)
            self._writer.write(annotated)
            self.frame_count += 1
        except Exception as exc:
            self.error = str(exc)
            logger.error("Failed to write video frame: %s", exc)
            self.close()

    def close(self) -> VideoRecordingResult:
        """Release the writer and return recording metadata."""

        if self._writer is not None:
            self._writer.release()
            self._writer = None
        return VideoRecordingResult(
            path=str(self.path),
            frame_count=self.frame_count,
            error=self.error,
            metadata={"fps": self.fps, "width": self.width, "height": self.height},
        )


def annotate_frame(
    frame: np.ndarray,
    overlay: VideoOverlay | dict[str, Any],
    *,
    width: int,
    height: int,
) -> np.ndarray:
    """Draw overlay text on a BGR frame."""

    if isinstance(overlay, dict):
        overlay = VideoOverlay(**overlay)

    canvas = cv2.resize(frame, (width, height)) if frame.shape[1] != width or frame.shape[0] != height else frame.copy()
    lines = [
        f"ID: {overlay.experiment_id}",
        f"FSM: {overlay.fsm_state}",
        f"time: {overlay.sim_time:.2f}s",
        f"ball_speed: {overlay.ball_speed:.2f} m/s",
        f"dir_err: {overlay.direction_error_deg:.1f} deg",
        f"strength: {overlay.kick_strength:.2f}",
        f"target_dir: {overlay.target_direction_deg:.1f} deg",
        f"result: {overlay.success_label}",
    ]
    if overlay.ball_xyz:
        lines.append(f"ball: {overlay.ball_xyz}")
    if overlay.goal_status:
        lines.append(f"goal: {overlay.goal_status}")
    if overlay.failure_reason:
        lines.append(f"fail: {overlay.failure_reason}")

    y = 24
    for line in lines:
        cv2.putText(canvas, line, (12, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (20, 20, 20), 3, cv2.LINE_AA)
        cv2.putText(canvas, line, (12, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
        y += 22
    return canvas

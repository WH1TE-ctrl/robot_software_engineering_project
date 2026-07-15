"""Tests for off-screen video recording."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import numpy as np

from common.config_loader import load_config
from project3_kick_control.adapters.mock_adapter import MockAdapter
from project3_kick_control.environment.mock_env import MockKickEnvironment
from project3_kick_control.evaluation.video_recorder import VideoOverlay, VideoRecorder, annotate_frame

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "default_kick.yaml"


def test_mock_render_frame_returns_bgr_array() -> None:
    config = load_config(DEFAULT_CONFIG)
    env = MockKickEnvironment()
    env.reset(config, seed=42)

    frame = env.render_frame()

    assert isinstance(frame, np.ndarray)
    assert frame.shape == (480, 640, 3)
    assert frame.dtype == np.uint8


def test_annotate_frame_draws_overlay_text() -> None:
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    overlay = VideoOverlay(
        experiment_id="trial-001",
        fsm_state="CONTACT",
        sim_time=1.25,
        ball_speed=2.5,
        direction_error_deg=12.0,
        kick_strength=0.7,
        target_direction_deg=0.0,
        success_label="RUNNING",
        failure_reason="",
    )

    annotated = annotate_frame(frame, overlay, width=640, height=480)

    assert annotated.shape == (480, 640, 3)
    assert annotated.sum() > 0


def test_video_recorder_writes_mp4(tmp_path: Path) -> None:
    output = tmp_path / "demo.mp4"
    recorder = VideoRecorder(output, fps=10.0)
    frame = np.full((480, 640, 3), 128, dtype=np.uint8)
    overlay = VideoOverlay(experiment_id="trial-002", fsm_state="PREPARE")

    recorder.write_frame(frame, overlay)
    result = recorder.close()

    assert result.error == ""
    assert result.frame_count == 1
    assert output.exists()
    assert output.stat().st_size > 0


def test_mock_adapter_records_video_when_enabled(tmp_path: Path) -> None:
    config = load_config(DEFAULT_CONFIG)
    config["simulation"]["record_video"] = True
    config["mock"]["success_probability"] = 1.0
    config["mock"]["fall_probability"] = 0.0
    config["mock"]["direction_noise_deg"] = 0.0
    config["mock"]["speed_noise_std"] = 0.0
    video_path = tmp_path / "kick_demo.mp4"
    adapter = MockAdapter(config=config, config_path=DEFAULT_CONFIG)

    log = adapter.run_kick(seed=42, experiment_id="video-test-001", video_path=video_path)

    assert log.experiment_id == "video-test-001"
    assert adapter.last_video_result is not None
    assert adapter.last_video_result.error == ""
    assert adapter.last_video_result.frame_count > 0
    assert video_path.exists()


def test_video_encoding_failure_does_not_break_evaluation(tmp_path: Path) -> None:
    config = load_config(DEFAULT_CONFIG)
    config["simulation"]["record_video"] = True
    config["mock"]["success_probability"] = 1.0
    config["mock"]["fall_probability"] = 0.0
    adapter = MockAdapter(config=config, config_path=DEFAULT_CONFIG)

    with patch("project3_kick_control.evaluation.video_recorder.cv2.VideoWriter") as mock_writer:
        mock_writer.return_value.isOpened.return_value = False
        log = adapter.run_kick(
            seed=42,
            experiment_id="video-fail-001",
            video_path=tmp_path / "broken.mp4",
        )

    assert log.experiment_id == "video-fail-001"
    assert adapter.last_video_result is not None
    assert adapter.last_video_result.error != ""
    assert adapter.last_video_result.frame_count == 0

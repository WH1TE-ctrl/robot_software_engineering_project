"""Unit tests for LiveMujocoRunner (headless, no GUI)."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

from project3_kick_control.adapters.live_mujoco_runner import LiveMujocoRunner

T1_STABLE = "project3_kick_control/configs/t1_kick_stable.yaml"
REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def mujoco_available() -> bool:
    try:
        import mujoco  # noqa: F401
    except ImportError:
        return False
    return True


def test_live_runner_resolves_relative_config_from_foreign_cwd(mujoco_available: bool) -> None:
    if not mujoco_available:
        pytest.skip("MuJoCo not installed")
    old_cwd = os.getcwd()
    try:
        os.chdir(tempfile.gettempdir())
        with LiveMujocoRunner(T1_STABLE, seed=42) as runner:
            assert runner.config_path.is_absolute()
            assert runner.config_path == REPO_ROOT / T1_STABLE
            assert runner.config_path.exists()
    finally:
        os.chdir(old_cwd)


def test_live_runner_headless_tick(mujoco_available: bool) -> None:
    if not mujoco_available:
        pytest.skip("MuJoCo not installed")
    with LiveMujocoRunner(T1_STABLE, seed=42) as runner:
        log = runner.run_headless()
    assert log.effective_contact
    assert log.ball_distance > 0.5
    assert isinstance(log.success["overall_success"], bool)


def test_view_script_help() -> None:
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[2] / "scripts" / "view_t1_kick_live.py"
    result = subprocess.run(
        [sys.executable, str(script), "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "--duration" in result.stdout

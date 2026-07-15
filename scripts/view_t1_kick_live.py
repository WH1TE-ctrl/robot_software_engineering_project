#!/usr/bin/env python3
"""Live MuJoCo viewer for T1 kick control (FSM + controller driven)."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_CONFIG = "project3_kick_control/configs/t1_kick_stable.yaml"


def _resolve_config(path: str) -> Path:
    """Resolve config path relative to project root (IDE cwd may differ)."""

    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    return PROJECT_ROOT / candidate


def _ensure_mujoco_gl() -> None:
    os.environ.setdefault("MUJOCO_GL", "egl")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Open MuJoCo Viewer and run T1 kick with project controllers.",
    )
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="YAML config path.")
    parser.add_argument("--seed", type=int, default=None, help="Random seed override.")
    parser.add_argument(
        "--duration",
        type=float,
        default=5.0,
        help="Maximum simulation time to run (seconds).",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=1.0,
        help="Playback speed multiplier (1.0 = real-time).",
    )
    parser.add_argument(
        "--pause-on-end",
        action="store_true",
        help="Keep viewer open after the kick finishes until the window is closed.",
    )
    overlay = parser.add_mutually_exclusive_group()
    overlay.add_argument(
        "--overlay",
        action="store_true",
        help="Print FSM/ball status to the console during playback.",
    )
    overlay.add_argument(
        "--no-overlay",
        action="store_true",
        help="Disable console status overlay (default).",
    )
    return parser


def _print_summary(log) -> None:
    print("\n=== Evaluation Summary ===")
    print(f"effective_contact     : {log.effective_contact}")
    print(f"ball_distance         : {log.ball_distance:.3f} m")
    print(f"maximum_ball_speed    : {log.maximum_ball_speed:.3f} m/s")
    print(f"direction_error_deg   : {log.direction_error_deg:.2f}")
    print(f"robot_fell            : {log.robot_fell}")
    print(f"stability_success     : {log.success['stability_success']}")
    print(f"overall_success       : {log.success['overall_success']}")
    if log.failure_reason:
        print(f"failure_reason        : {log.failure_reason}")


def _gui_help() -> str:
    return (
        "\n[view_t1_kick_live] MuJoCo Viewer could not start.\n"
        "  - WSL: ensure WSLg is enabled (Windows 11) or use a desktop session with OpenGL/GLFW.\n"
        "  - Try: export MUJOCO_GL=glfw  (interactive viewer) or unset MUJOCO_GL.\n"
        "  - Headless fallback: bash scripts/run_t1_mujoco_demo.sh\n"
        "  - Watch MP4: outputs/videos/t1_kick_demo.mp4\n"
        "See docs/live_viewer_usage.md for VSCode/PyCharm setup.\n"
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    os.chdir(PROJECT_ROOT)
    _ensure_mujoco_gl()

    try:
        import mujoco.viewer
    except ImportError as exc:
        print(f"[view_t1_kick_live] mujoco.viewer not available: {exc}")
        print(_gui_help())
        return 1

    from project3_kick_control.adapters.live_mujoco_runner import LiveMujocoRunner

    overlay = bool(args.overlay)
    config_path = _resolve_config(args.config)
    runner = LiveMujocoRunner(config_path, seed=args.seed)
    log = None
    summary_printed = False

    try:
        runner.start()
        dt = runner.dt
        speed = max(float(args.speed), 1e-6)
        duration = max(float(args.duration), dt)
        last_overlay = 0.0

        try:
            with mujoco.viewer.launch_passive(runner.model, runner.data) as viewer:
                while viewer.is_running():
                    if not runner.finished and runner.sim_time < duration:
                        wall0 = time.perf_counter()
                        runner.tick()
                        if overlay and runner.sim_time - last_overlay >= 0.25:
                            for line in runner.overlay_lines():
                                print(line)
                            last_overlay = runner.sim_time
                        elapsed = time.perf_counter() - wall0
                        target = dt / speed
                        if target > elapsed:
                            time.sleep(target - elapsed)
                    elif not summary_printed:
                        log = runner.finalize()
                        _print_summary(log)
                        summary_printed = True
                        if not args.pause_on_end:
                            break

                    viewer.sync()
                    if summary_printed and not args.pause_on_end:
                        break
                    if summary_printed:
                        time.sleep(0.02)

        except Exception as exc:
            print(f"[view_t1_kick_live] Viewer error: {exc}")
            print(_gui_help())
            return 1

        if log is None and not summary_printed:
            log = runner.finalize()
            _print_summary(log)
        return 0
    finally:
        runner.close()


if __name__ == "__main__":
    raise SystemExit(main())

"""Unit tests for Booster T1 kick target generation."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from common.config_loader import load_config
from project3_kick_control.control.t1_kick_targets import build_phase_targets, compute_t1_target
from project3_kick_control.environment.t1_scene import T1_ACTUATOR_ORDER

PROJECT_ROOT = Path(__file__).resolve().parents[2]
T1_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "t1_kick.yaml"
T1_STABLE_CONFIG = PROJECT_ROOT / "project3_kick_control" / "configs" / "t1_kick_stable.yaml"


def test_build_phase_targets_has_23_dof() -> None:
    config = load_config(T1_CONFIG)
    targets = build_phase_targets(config)

    assert len(targets) >= 5
    for target in targets.values():
        assert target.shape == (len(T1_ACTUATOR_ORDER),)


def test_contact_phase_extends_kick_leg_more_than_prepare() -> None:
    config = load_config(T1_CONFIG)
    targets = build_phase_targets(config)
    right_knee = T1_ACTUATOR_ORDER.index("Right_Knee_Pitch")

    assert targets["contact"][right_knee] < targets["prepare"][right_knee]


def test_compute_t1_target_reaches_phase_target_at_end() -> None:
    config = load_config(T1_CONFIG)
    start = build_phase_targets(config)["prepare"]
    end, _ = compute_t1_target(
        fsm_state="FORWARD_SWING",
        phase_time=0.24,
        phase_duration=0.24,
        phase_start_q=start,
        config=config,
    )
    expected = build_phase_targets(config)["swing_forward"]
    assert np.allclose(end, expected, atol=1e-6)


def test_stable_flat_enhancement_changes_contact_ankle() -> None:
    from project3_kick_control.control.kick_aim import is_flat_kick_enhanced

    plain = load_config(T1_CONFIG)
    stable = load_config(T1_STABLE_CONFIG)
    assert not is_flat_kick_enhanced(plain)
    assert is_flat_kick_enhanced(stable)

    ank = T1_ACTUATOR_ORDER.index("Right_Ankle_Pitch")
    plain_contact = build_phase_targets(plain)["contact"][ank]
    stable_contact = build_phase_targets(stable)["contact"][ank]
    assert stable_contact != pytest.approx(plain_contact)

    knee = T1_ACTUATOR_ORDER.index("Right_Knee_Pitch")
    assert build_phase_targets(stable)["swing_back"][knee] != pytest.approx(
        build_phase_targets(plain)["swing_back"][knee]
    )

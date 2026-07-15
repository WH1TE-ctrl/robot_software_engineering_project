"""Generate goal-tuning variant configs from residual_kick_hard.yaml."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = (ROOT / "project3_kick_control/configs/residual_kick_hard.yaml").read_text(encoding="utf-8")

variants = [
    ("residual_kick_hard_s088.yaml", "residual_flat_kick_hard_s088", "0.75", "0.88", False),
    ("residual_kick_hard_s090.yaml", "residual_flat_kick_hard_s090", "0.75", "0.90", False),
    ("residual_kick_hard_s092_swing.yaml", "residual_flat_kick_hard_s092_swing", "0.75", "0.92", True),
]

for fname, exp_name, old_strength, new_strength, swing in variants:
    text = BASE.replace("name: residual_flat_kick_hard", f"name: {exp_name}", 1)
    text = text.replace(f"strength: {old_strength}", f"strength: {new_strength}", 1)
    if swing:
        text = text.replace("forward_swing: 0.2", "forward_swing: 0.16", 1)
        text = text.replace("contact: 0.1", "contact: 0.08", 1)
        text = text.replace(
            "  FORWARD_SWING:\n    duration: 0.2\n    joint_positions:\n      joint_00: -0.08\n      joint_01: 0.10\n      joint_02: 0.45\n      joint_03: -0.10\n      joint_04: -0.10",
            "  FORWARD_SWING:\n    duration: 0.16\n    joint_positions:\n      joint_00: -0.08\n      joint_01: 0.10\n      joint_02: 0.55\n      joint_03: -0.05\n      joint_04: -0.15",
            1,
        )
        text = text.replace(
            "      joint_02: 1.2\n      joint_03: 0.8\n      joint_04: 0.4",
            "      joint_02: 1.6\n      joint_03: 1.0\n      joint_04: 0.6",
            1,
        )
        text = text.replace(
            "    kp_scale: 1.2\n    kd_scale: 1.0\n    transition_type: quintic\n  CONTACT:",
            "    kp_scale: 1.3\n    kd_scale: 1.0\n    transition_type: quintic\n  CONTACT:",
            1,
        )
        text = text.replace(
            "  CONTACT:\n    duration: 0.1\n    joint_positions:\n      joint_00: -0.08\n      joint_01: 0.10\n      joint_02: 0.50\n      joint_03: -0.05\n      joint_04: -0.10",
            "  CONTACT:\n    duration: 0.08\n    joint_positions:\n      joint_00: -0.08\n      joint_01: 0.10\n      joint_02: 0.58\n      joint_03: -0.04\n      joint_04: -0.12",
            1,
        )
        text = text.replace(
            "      joint_02: 1.0\n      joint_03: 0.5\n      joint_04: 0.2\n      joint_05: 0.0\n    kp_scale: 1.2\n    kd_scale: 1.0\n    transition_type: hold",
            "      joint_02: 1.2\n      joint_03: 0.6\n      joint_04: 0.3\n      joint_05: 0.0\n    kp_scale: 1.2\n    kd_scale: 1.0\n    transition_type: hold",
            1,
        )
    out = ROOT / "project3_kick_control/configs" / fname
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out.name}")

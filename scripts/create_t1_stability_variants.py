"""Generate T1 stability tuning variant configs from t1_kick.yaml."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = (ROOT / "project3_kick_control/configs/t1_kick.yaml").read_text(encoding="utf-8")

VARIANTS: dict[str, list[tuple[str, str]]] = {
    "t1_kick_lower_strength.yaml": [
        ("name: t1_full_model_kick", "name: t1_kick_lower_strength"),
        ("strength: 0.75", "strength: 0.65"),
    ],
    "t1_kick_slower_recover.yaml": [
        ("name: t1_full_model_kick", "name: t1_kick_slower_recover"),
        ("retract: 0.45", "retract: 0.65"),
        ("recover: 1.20", "recover: 1.60"),
    ],
    "t1_kick_stronger_balance.yaml": [
        ("name: t1_full_model_kick", "name: t1_kick_stronger_balance"),
        ("roll_kp: 0.55", "roll_kp: 0.75"),
        ("pitch_kp: 0.55", "pitch_kp: 0.75"),
        ("maximum_correction: 0.22", "maximum_correction: 0.30"),
    ],
    "t1_kick_stable.yaml": [
        ("name: t1_full_model_kick", "name: t1_kick_stable"),
        ("strength: 0.75", "strength: 0.68"),
        ("retract: 0.45", "retract: 0.60"),
        ("recover: 1.20", "recover: 1.50"),
        ("roll_kp: 0.55", "roll_kp: 0.70"),
        ("pitch_kp: 0.55", "pitch_kp: 0.70"),
        ("maximum_correction: 0.22", "maximum_correction: 0.28"),
        ("forward_swing: 0.24", "forward_swing: 0.22"),
        ("contact: 0.06", "contact: 0.07"),
    ],
}

for fname, replacements in VARIANTS.items():
    text = BASE
    for old, new in replacements:
        if old not in text:
            raise SystemError(f"{fname}: missing pattern {old!r}")
        text = text.replace(old, new, 1)
    out = ROOT / "project3_kick_control/configs" / fname
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out.name}")

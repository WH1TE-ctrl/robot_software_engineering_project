"""Booster T1 joint targets for the course-project kick FSM."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from project3_kick_control.control.kick_aim import chip_params, flat_params, is_chip_kick, is_flat_kick_enhanced
from project3_kick_control.control.trajectory import QuinticTrajectoryPlanner
from project3_kick_control.environment.t1_scene import T1_ACTUATOR_ORDER

FSM_TO_T1_PHASE: dict[str, str] = {
    "PREPARE": "prepare",
    "SHIFT_WEIGHT": "support_shift",
    "LIFT_LEG": "lift_leg",
    "BACK_SWING": "swing_back",
    "FORWARD_SWING": "swing_forward",
    "CONTACT": "contact",
    "RETRACT": "retract",
    "RECOVER": "recover",
    "STABLE": "recover",
}


def kick_leg_actuator_indices(kick_leg: str) -> list[int]:
    """Return actuator indices for the kicking leg's hip/knee/ankle chain."""

    prefix = "Right" if kick_leg == "right" else "Left"
    indices: list[int] = []
    for index, name in enumerate(T1_ACTUATOR_ORDER):
        if not name.startswith(prefix):
            continue
        if any(part in name for part in ("Hip", "Knee", "Ankle")):
            indices.append(index)
    return indices


def _smoothstep(alpha: float) -> float:
    alpha = float(np.clip(alpha, 0.0, 1.0))
    return alpha * alpha * (3.0 - 2.0 * alpha)


def _home_pose() -> np.ndarray:
    return np.array(
        [
            0.0, 0.0,
            0.0, -1.4, 0.0, -0.4,
            0.0, 1.4, 0.0, 0.4,
            0.0,
            -0.2, 0.0, 0.0, 0.4, -0.2, 0.0,
            -0.2, 0.0, 0.0, 0.4, -0.2, 0.0,
        ],
        dtype=np.float64,
    )


def _joint_indices() -> dict[str, int]:
    return {name: index for index, name in enumerate(T1_ACTUATOR_ORDER)}


def _leg_indices(leg: str) -> dict[str, int]:
    names = _joint_indices()
    if leg == "left":
        return {
            "hip_p": names["Left_Hip_Pitch"],
            "knee": names["Left_Knee_Pitch"],
            "ank_p": names["Left_Ankle_Pitch"],
            "hip_r": names["Left_Hip_Roll"],
            "ank_r": names["Left_Ankle_Roll"],
            "sup_hip_p": names["Right_Hip_Pitch"],
            "sup_knee": names["Right_Knee_Pitch"],
            "sup_ank_p": names["Right_Ankle_Pitch"],
            "sup_hip_r": names["Right_Hip_Roll"],
            "sup_ank_r": names["Right_Ankle_Roll"],
            "sup_prefix": "Right",
            "kick_prefix": "Left",
        }
    return {
        "hip_p": names["Right_Hip_Pitch"],
        "knee": names["Right_Knee_Pitch"],
        "ank_p": names["Right_Ankle_Pitch"],
        "hip_r": names["Right_Hip_Roll"],
        "ank_r": names["Right_Ankle_Roll"],
        "sup_hip_p": names["Left_Hip_Pitch"],
        "sup_knee": names["Left_Knee_Pitch"],
        "sup_ank_p": names["Left_Ankle_Pitch"],
        "sup_hip_r": names["Left_Hip_Roll"],
        "sup_ank_r": names["Left_Ankle_Roll"],
        "sup_prefix": "Left",
        "kick_prefix": "Right",
    }


def _apply_support_stance(
    q: np.ndarray,
    idx: dict[str, int],
    *,
    roll_rad: float,
    knee_extra: float,
    ank_roll_rad: float,
    ank_pitch_extra: float = 0.0,
) -> None:
    q[idx["sup_hip_r"]] = roll_rad
    q[idx["sup_knee"]] += knee_extra
    q[idx["sup_ank_r"]] = ank_roll_rad
    q[idx["sup_ank_p"]] += ank_pitch_extra


def _apply_arm_counter_swing(
    q: np.ndarray,
    names: dict[str, int],
    kick_leg: str,
    *,
    swing_rad: float,
    elbow_bend: float = 0.30,
) -> None:
    if kick_leg == "right":
        q[names["Left_Shoulder_Pitch"]] = -swing_rad
        q[names["Right_Shoulder_Pitch"]] = 0.75 * swing_rad
        q[names["Left_Elbow_Pitch"]] = -elbow_bend
        q[names["Right_Elbow_Pitch"]] = 0.55 * elbow_bend
    else:
        q[names["Right_Shoulder_Pitch"]] = -swing_rad
        q[names["Left_Shoulder_Pitch"]] = 0.75 * swing_rad
        q[names["Right_Elbow_Pitch"]] = -elbow_bend
        q[names["Left_Elbow_Pitch"]] = 0.55 * elbow_bend


def _enhance_chip_pose(
    q: np.ndarray,
    *,
    leg: str,
    idx: dict[str, int],
    params: dict[str, float],
    phase: str,
    power: float,
) -> np.ndarray:
    """Add whole-body chip cues on top of the kick-leg pose for one phase."""

    names = _joint_indices()
    out = q.copy()

    support_roll = math.radians(params["support_hip_roll_deg"])
    support_knee = math.radians(params["support_knee_extra_deg"])
    support_ank_roll = math.radians(params["support_ankle_roll_deg"])
    waist_lean = math.radians(params["waist_lean_deg"])
    arm_swing = math.radians(params["arm_swing_deg"])
    lift_hip = math.radians(params["lift_hip_extra_deg"])
    lift_knee = math.radians(params["lift_knee_extra_deg"])
    lift_ank = math.radians(params["lift_toe_down_deg"])
    back_knee = math.radians(params["back_swing_knee_extra_deg"])
    follow_hip = max(0.0, params["follow_through_height"]) * 1.6

    if phase == "support_shift":
        _apply_support_stance(
            out,
            idx,
            roll_rad=support_roll,
            knee_extra=support_knee,
            ank_roll_rad=support_ank_roll,
            ank_pitch_extra=-0.04,
        )
        out[idx["hip_p"]] -= 0.12 * power
        out[names["Waist"]] = -0.35 * waist_lean
        _apply_arm_counter_swing(out, names, leg, swing_rad=0.45 * arm_swing)

    elif phase == "lift_leg":
        _apply_support_stance(
            out,
            idx,
            roll_rad=support_roll,
            knee_extra=0.55 * support_knee,
            ank_roll_rad=support_ank_roll,
            ank_pitch_extra=-0.05,
        )
        out[idx["hip_p"]] += lift_hip
        out[idx["knee"]] += lift_knee
        out[idx["ank_p"]] = -lift_ank
        out[names["Waist"]] = -0.25 * waist_lean
        _apply_arm_counter_swing(out, names, leg, swing_rad=0.85 * arm_swing)

    elif phase == "swing_back":
        _apply_support_stance(
            out,
            idx,
            roll_rad=0.85 * support_roll,
            knee_extra=0.35 * support_knee,
            ank_roll_rad=support_ank_roll,
        )
        out[idx["knee"]] += back_knee
        out[idx["ank_p"]] += 0.06
        out[names["Waist"]] = -0.15 * waist_lean
        _apply_arm_counter_swing(out, names, leg, swing_rad=1.05 * arm_swing, elbow_bend=0.38)

    elif phase == "swing_forward":
        _apply_support_stance(
            out,
            idx,
            roll_rad=0.9 * support_roll,
            knee_extra=0.2 * support_knee,
            ank_roll_rad=support_ank_roll,
            ank_pitch_extra=-0.03,
        )
        out[idx["hip_p"]] -= 0.12 * power + 0.08 * follow_hip
        out[idx["knee"]] -= 0.10 * power
        out[idx["ank_p"]] = 0.70 * math.radians(params["contact_foot_pitch_deg"])
        out[names["Waist"]] = 0.65 * waist_lean
        _apply_arm_counter_swing(out, names, leg, swing_rad=0.65 * arm_swing)

    elif phase == "contact":
        _apply_support_stance(
            out,
            idx,
            roll_rad=0.75 * support_roll,
            knee_extra=0.15 * support_knee,
            ank_roll_rad=support_ank_roll,
        )
        out[idx["hip_p"]] -= 0.10 * follow_hip
        out[idx["knee"]] -= 0.08 * power
        out[idx["ank_p"]] = math.radians(params["contact_foot_pitch_deg"])
        out[names["Waist"]] = 0.85 * waist_lean
        _apply_arm_counter_swing(out, names, leg, swing_rad=0.5 * arm_swing)

    elif phase == "retract":
        _apply_support_stance(
            out,
            idx,
            roll_rad=0.5 * support_roll,
            knee_extra=0.45 * support_knee,
            ank_roll_rad=0.6 * support_ank_roll,
            ank_pitch_extra=-0.10,
        )
        out[idx["hip_p"]] -= 0.12 * follow_hip
        out[idx["knee"]] += 0.12
        out[idx["ank_p"]] += 0.10
        out[names["Waist"]] = 0.2 * waist_lean
        _apply_arm_counter_swing(out, names, leg, swing_rad=0.25 * arm_swing, elbow_bend=0.18)

    elif phase == "recover":
        _apply_arm_counter_swing(out, names, leg, swing_rad=0.08 * arm_swing, elbow_bend=0.05)

    return out


def _enhance_flat_pose(
    q: np.ndarray,
    *,
    leg: str,
    idx: dict[str, int],
    params: dict[str, float],
    phase: str,
    power: float,
) -> np.ndarray:
    """Add subtle whole-body flat-kick cues (support load, arm counter-swing)."""

    names = _joint_indices()
    out = q.copy()

    support_roll = math.radians(params["support_hip_roll_deg"])
    support_knee = math.radians(params["support_knee_extra_deg"])
    support_ank_roll = math.radians(params["support_ankle_roll_deg"])
    waist_lean = math.radians(params["waist_lean_deg"])
    arm_swing = math.radians(params["arm_swing_deg"])
    kick_back = math.radians(params["kick_leg_back_deg"])
    back_knee = math.radians(params["back_swing_knee_extra_deg"])
    contact_ank = math.radians(params["contact_foot_pitch_deg"])

    if phase == "prepare":
        out[idx["sup_knee"]] += 0.04 * support_knee
        out[names["Waist"]] = -0.08 * waist_lean

    if phase == "support_shift":
        _apply_support_stance(
            out,
            idx,
            roll_rad=support_roll,
            knee_extra=support_knee,
            ank_roll_rad=support_ank_roll,
        )
        out[idx["hip_p"]] -= kick_back * power
        out[names["Waist"]] = -0.25 * waist_lean
        _apply_arm_counter_swing(out, names, leg, swing_rad=0.35 * arm_swing)

    elif phase == "lift_leg":
        _apply_support_stance(
            out,
            idx,
            roll_rad=0.85 * support_roll,
            knee_extra=0.45 * support_knee,
            ank_roll_rad=support_ank_roll,
        )
        out[idx["knee"]] += 0.08 * power
        out[idx["ank_p"]] -= 0.04
        out[names["Waist"]] = -0.15 * waist_lean
        _apply_arm_counter_swing(out, names, leg, swing_rad=0.55 * arm_swing)

    elif phase == "swing_back":
        _apply_support_stance(
            out,
            idx,
            roll_rad=0.75 * support_roll,
            knee_extra=0.3 * support_knee,
            ank_roll_rad=support_ank_roll,
        )
        out[idx["knee"]] += back_knee * (0.6 + 0.4 * power)
        out[idx["hip_p"]] += 0.06 * kick_back
        _apply_arm_counter_swing(out, names, leg, swing_rad=0.85 * arm_swing, elbow_bend=0.22)

    elif phase == "swing_forward":
        _apply_support_stance(
            out,
            idx,
            roll_rad=0.7 * support_roll,
            knee_extra=0.15 * support_knee,
            ank_roll_rad=support_ank_roll,
        )
        out[idx["hip_p"]] -= 0.04 * power
        out[idx["ank_p"]] = 0.55 * contact_ank
        out[names["Waist"]] = 0.45 * waist_lean
        _apply_arm_counter_swing(out, names, leg, swing_rad=0.5 * arm_swing)

    elif phase == "contact":
        _apply_support_stance(
            out,
            idx,
            roll_rad=0.6 * support_roll,
            knee_extra=0.1 * support_knee,
            ank_roll_rad=support_ank_roll,
        )
        out[idx["ank_p"]] = contact_ank
        out[idx["knee"]] -= 0.05 * power
        out[names["Waist"]] = 0.55 * waist_lean
        _apply_arm_counter_swing(out, names, leg, swing_rad=0.35 * arm_swing)

    elif phase == "retract":
        _apply_support_stance(
            out,
            idx,
            roll_rad=0.45 * support_roll,
            knee_extra=0.35 * support_knee,
            ank_roll_rad=0.6 * support_ank_roll,
            ank_pitch_extra=-0.06,
        )
        _apply_arm_counter_swing(out, names, leg, swing_rad=0.15 * arm_swing, elbow_bend=0.12)

    elif phase == "recover":
        _apply_arm_counter_swing(out, names, leg, swing_rad=0.05 * arm_swing, elbow_bend=0.04)

    return out


def build_phase_targets(config: dict[str, Any]) -> dict[str, np.ndarray]:
    """Build T1 actuator targets for each kick phase.

    Chip / 高踢模式下抬高前摆路径，并将触球踝关节 pitch 置为可配置挑射姿态。
    全身协同：支撑腿承重、手臂反向摆动、躯干前倾、收腿缓冲。
    """

    power = float(config.get("kick", {}).get("strength", 0.7))
    leg = str(config.get("kick", {}).get("leg", "right"))
    idx = _leg_indices(leg)
    q_home = _home_pose()

    stance_hip, stance_knee, stance_ank = -0.26, 0.66, -0.36
    q_stable = q_home.copy()
    for joint_index in (idx["hip_p"], idx["knee"], idx["ank_p"], idx["sup_hip_p"], idx["sup_knee"], idx["sup_ank_p"]):
        if joint_index in (idx["hip_p"], idx["sup_hip_p"]):
            q_stable[joint_index] = stance_hip
        elif joint_index in (idx["knee"], idx["sup_knee"]):
            q_stable[joint_index] = stance_knee
        else:
            q_stable[joint_index] = stance_ank

    def kick_leg(hip_val: float, knee_val: float, ank_val: float | None = None) -> np.ndarray:
        out = q_stable.copy()
        out[idx["hip_p"]] = hip_val
        out[idx["knee"]] = knee_val
        if ank_val is not None:
            out[idx["ank_p"]] = ank_val
        return out

    forward_ank = 0.12
    contact_ank = 0.15
    lift_bonus = 0.0
    chip_mode = is_chip_kick(config)
    flat_mode = is_flat_kick_enhanced(config) and not chip_mode
    params: dict[str, float] = {}
    flat_tune: dict[str, float] = {}
    if chip_mode:
        params = chip_params(config)
        contact_ank = math.radians(params["contact_foot_pitch_deg"])
        forward_ank = 0.55 * contact_ank + 0.04
        lift_bonus = max(0.0, params["follow_through_height"]) * 2.2
    elif flat_mode:
        flat_tune = flat_params(config)

    targets = {
        "prepare": q_stable.copy(),
        "support_shift": q_stable.copy(),
        "lift_leg": kick_leg(
            stance_hip + 0.10 * power + 0.35 * lift_bonus,
            stance_knee + 0.28 * power + 0.45 * lift_bonus,
            stance_ank + 0.03 + 0.15 * lift_bonus,
        ),
        "swing_back": kick_leg(
            stance_hip + 0.25 * power + 0.20 * lift_bonus,
            stance_knee + 0.55 * power + 0.25 * lift_bonus,
        ),
        "swing_forward": kick_leg(
            stance_hip - 0.40 * power - 0.10 * lift_bonus,
            stance_knee - 0.25 * power,
            forward_ank,
        ),
        "contact": kick_leg(
            stance_hip - 0.45 * power - 0.12 * lift_bonus,
            stance_knee - 0.35 * power,
            contact_ank,
        ),
        "retract": kick_leg(
            stance_hip - 0.10 * power - 0.04 * lift_bonus,
            stance_knee + 0.18,
            stance_ank + 0.22,
        ) if chip_mode else kick_leg(
            stance_hip - 0.06 * power,
            stance_knee + 0.14,
            stance_ank + 0.16,
        ) if flat_mode else q_stable.copy(),
        "recover": q_stable.copy(),
    }

    if chip_mode:
        for phase_key in (
            "support_shift",
            "lift_leg",
            "swing_back",
            "swing_forward",
            "contact",
            "retract",
            "recover",
        ):
            targets[phase_key] = _enhance_chip_pose(
                targets[phase_key],
                leg=leg,
                idx=idx,
                params=params,
                phase=phase_key,
                power=power,
            )

    if flat_mode:
        for phase_key in (
            "prepare",
            "support_shift",
            "lift_leg",
            "swing_back",
            "swing_forward",
            "contact",
            "retract",
            "recover",
        ):
            targets[phase_key] = _enhance_flat_pose(
                targets[phase_key],
                leg=leg,
                idx=idx,
                params=flat_tune,
                phase=phase_key,
                power=power,
            )

    return targets


def stable_squat_pose(config: dict[str, Any]) -> np.ndarray:
    """Return the calibrated double-support squat used as the kick baseline."""

    return build_phase_targets(config)["prepare"].copy()


def compute_t1_target(
    *,
    fsm_state: str,
    phase_time: float,
    phase_duration: float,
    phase_start_q: np.ndarray,
    config: dict[str, Any],
    phase_start_dq: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Interpolate from phase start toward the T1 target with quintic easing."""

    phase_key = FSM_TO_T1_PHASE.get(fsm_state, "recover")
    targets = build_phase_targets(config)
    q_target = targets.get(phase_key, targets["recover"])
    duration = max(float(phase_duration), 1e-6)
    q0 = np.asarray(phase_start_q, dtype=np.float64)
    qf = np.asarray(q_target, dtype=np.float64)
    dq0 = np.zeros_like(q0) if phase_start_dq is None else np.asarray(phase_start_dq, dtype=np.float64)
    dqf = np.zeros_like(q0)
    t = float(np.clip(phase_time, 0.0, duration))
    ddq0 = np.zeros_like(q0)
    ddqf = np.zeros_like(q0)
    point = QuinticTrajectoryPlanner().evaluate(q0, qf, dq0, dqf, ddq0, ddqf, duration, t)
    return np.asarray(point.position, dtype=np.float64), np.asarray(point.velocity, dtype=np.float64)

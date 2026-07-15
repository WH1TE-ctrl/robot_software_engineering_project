"""MuJoCo kick environment with placeholder or external MJCF models."""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Any

import cv2
import mujoco
import numpy as np
import yaml

from common.enums import ActionType, SimulationStatus
from common.exceptions import EnvironmentError
from common.interfaces import RobotAction, WorldState
from project3_kick_control.control.kick_aim import chip_params, is_chip_kick, yaw_quaternion_wxyz
from project3_kick_control.environment.base_env import BaseKickEnvironment
from project3_kick_control.environment.t1_scene import (
    T1_ACTUATOR_ORDER,
    is_booster_t1_config,
    load_t1_kick_model,
)

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PLACEHOLDER_MODEL = PACKAGE_ROOT / "models" / "placeholder_kick_scene.xml"

# T1 触球冲量仅在这些 FSM 阶段接受（避免摆腿/移重心时脚蹭球就起飞）
T1_BALL_BOOST_PHASES: frozenset[str] = frozenset({"forward_swing", "contact"})


def kick_phase_allows_t1_ball_boost(action_id: str) -> bool:
    """Return whether the current action id is in a kick-contact-eligible FSM phase."""

    token = action_id.lower().rsplit("-", 1)[-1]
    return token in T1_BALL_BOOST_PHASES


def is_kick_foot_ball_collision(body1: str, body2: str, *, kick_leg: str) -> bool:
    """Return True when the collision is between the ball and the designated kick foot."""

    kick_foot = "right_foot_link" if kick_leg == "right" else "left_foot_link"
    names = {body1, body2}
    return "ball" in names and kick_foot in names


class MujocoKickEnvironment(BaseKickEnvironment):
    """Load a MuJoCo scene, step physics, and expose WorldState."""

    def __init__(self) -> None:
        self.config: dict[str, Any] = {}
        self.rng = random.Random()
        self.model: mujoco.MjModel | None = None
        self.data: mujoco.MjData | None = None
        self.renderer: mujoco.Renderer | None = None
        self.time = 0.0
        self.step_index = 0
        self.done = False
        self.closed = False
        self.status = SimulationStatus.RUNNING
        self.joint_names: list[str] = []
        self.joint_to_qpos: dict[str, int] = {}
        self.joint_to_qvel: dict[str, int] = {}
        self.joint_to_actuator: dict[str, int] = {}
        self.goal_position = [3.0, 0.0, 0.5]
        self.goal_width = 1.5
        self.goal_height = 1.0
        self.field_bounds = [-1.0, 4.0, -2.0, 2.0]
        self.last_action: RobotAction | None = None
        self.contact_happened = False
        self.robot_fell = False
        self.failure_reason = ""
        self._ball_qpos_adr = 0
        self._ball_qvel_adr = 0
        self._torso_body_id = -1
        self._kick_foot_body_id = -1
        self._render_error = ""
        self._use_t1 = False
        self._render_camera = "topdown"
        self._render_cameras: list[str] = []
        self._t1_base_anchor: np.ndarray | None = None
        self._t1_contact_boost_applied = False
        self._ball_anchor_pose: list[float] | None = None
        self._ball_anchor_quat: list[float] | None = None
        self._video_followthrough = False

    def reset(self, config: dict[str, Any], seed: int) -> WorldState:
        """Load the configured model and return the initial world state."""

        self.close_resources()
        if config.get("robot", {}).get("face_goal") and is_booster_t1_config(config):
            from project3_kick_control.control.kick_aim import configure_t1_spawn_facing_goal

            config = configure_t1_spawn_facing_goal(config, seed=seed)
        self.config = config
        self.rng.seed(seed)
        self.time = 0.0
        self.step_index = 0
        self.done = False
        self.closed = False
        self.status = SimulationStatus.RUNNING
        self.contact_happened = False
        self.robot_fell = False
        self.failure_reason = ""
        self.last_action = None
        self._render_error = ""
        self._t1_contact_boost_applied = False
        self._ball_anchor_pose = None
        self._ball_anchor_quat = None
        self._video_followthrough = bool(config.get("simulation", {}).get("video_followthrough", False))

        self._use_t1 = is_booster_t1_config(config)
        self._render_camera = str(config.get("simulation", {}).get("render_camera", "side" if self._use_t1 else "topdown"))
        cameras = config.get("simulation", {}).get("render_cameras")
        if isinstance(cameras, list) and cameras:
            self._render_cameras = [str(name) for name in cameras]
        else:
            self._render_cameras = [self._render_camera]

        try:
            if self._use_t1:
                self.model = load_t1_kick_model(config)
            else:
                model_path = resolve_model_path(config)
                self.model = mujoco.MjModel.from_xml_path(str(model_path))
        except FileNotFoundError as exc:
            raise EnvironmentError(str(exc)) from exc
        except Exception as exc:
            label = "t1" if self._use_t1 else resolve_model_path(config)
            raise EnvironmentError(f"mujoco_model_load_failed: {label}: {exc}") from exc

        self.data = mujoco.MjData(self.model)
        self.joint_names = list(T1_ACTUATOR_ORDER) if self._use_t1 else self._extract_joint_names(config)
        self._build_joint_maps()
        self._cache_body_ids()
        self._initialize_scene(config)
        mujoco.mj_forward(self.model, self.data)
        return self.get_state()

    def get_state(self) -> WorldState:
        """Return the current world state."""

        if self.model is None or self.data is None:
            raise EnvironmentError("MuJoCo environment is not initialized")

        joint_positions = [float(self.data.qpos[self.joint_to_qpos[name]]) for name in self.joint_names]
        joint_velocities = [float(self.data.qvel[self.joint_to_qvel[name]]) for name in self.joint_names]
        joint_torques = [
            float(self.data.actuator_force[self.joint_to_actuator[name]])
            if name in self.joint_to_actuator
            else 0.0
            for name in self.joint_names
        ]

        torso_position = self.data.xpos[self._torso_body_id].tolist()
        torso_quat_xyzw = self.data.xquat[self._torso_body_id]
        torso_orientation = [
            float(torso_quat_xyzw[0]),
            float(torso_quat_xyzw[1]),
            float(torso_quat_xyzw[2]),
            float(torso_quat_xyzw[3]),
        ]
        ball_position = self.data.qpos[self._ball_qpos_adr : self._ball_qpos_adr + 3].tolist()
        ball_velocity = self.data.qvel[self._ball_qvel_adr : self._ball_qvel_adr + 3].tolist()

        return WorldState(
            timestamp=self.time,
            step_index=self.step_index,
            joint_names=list(self.joint_names),
            joint_positions=joint_positions,
            joint_velocities=joint_velocities,
            joint_torques=joint_torques,
            torso_position=torso_position,
            torso_orientation=torso_orientation,
            torso_linear_velocity=[0.0, 0.0, 0.0],
            torso_angular_velocity=[0.0, 0.0, 0.0],
            left_foot_contact=True,
            right_foot_contact=self._kick_foot_near_ground(),
            ball_position=ball_position,
            ball_velocity=ball_velocity,
            goal_position=list(self.goal_position),
            goal_width=self.goal_width,
            goal_height=self.goal_height,
            field_bounds=list(self.field_bounds),
            simulation_status=self.status,
        )

    def apply_action(self, action: RobotAction) -> None:
        """Apply joint targets or kick impulse before the next physics step."""

        if self.closed:
            raise EnvironmentError("Cannot apply action after environment is closed")
        if self.model is None or self.data is None:
            raise EnvironmentError("MuJoCo environment is not initialized")

        self.last_action = action
        if action.action_type == ActionType.STOP:
            self.status = SimulationStatus.STOPPED
            self.done = True
            self._set_ball_velocity([0.0, 0.0, 0.0])
            return
        if action.action_type == ActionType.RESET:
            self.reset(self.config, int(self.config["experiment"]["seed"]))
            return

        if action.target_positions:
            names = action.joint_names or self.joint_names
            for index, joint_name in enumerate(names):
                actuator_id = self.joint_to_actuator.get(joint_name)
                if actuator_id is None:
                    continue
                self.data.ctrl[actuator_id] = float(action.target_positions[index])

        if action.action_type == ActionType.KICK:
            self._maybe_apply_kick_impulse(action)

    def step(self, dt: float | None = None) -> WorldState:
        """Advance MuJoCo physics by one or more internal steps."""

        if self.closed:
            raise EnvironmentError("Cannot step after environment is closed")
        if self.model is None or self.data is None:
            raise EnvironmentError("MuJoCo environment is not initialized")
        if self.done:
            return self.get_state()

        step_dt = float(dt if dt is not None else self.config["simulation"]["timestep"])
        if step_dt <= 0.0:
            raise EnvironmentError(f"dt must be positive, got {step_dt}")

        substeps = max(1, int(round(step_dt / self.model.opt.timestep)))
        kinematic_joints = self._use_t1 and bool(
            self.config.get("simulation", {}).get("t1_kinematic_joints", True)
        )
        for _ in range(substeps):
            mujoco.mj_step(self.model, self.data)
            if kinematic_joints:
                self._apply_t1_kinematic_joints()
            if self._use_t1 and self._t1_base_anchor is not None:
                self._apply_t1_base_anchor()
                if kinematic_joints:
                    mujoco.mj_forward(self.model, self.data)
            if self._use_t1:
                self._maybe_anchor_t1_ball_before_kick()

        self.time += step_dt
        self.step_index += 1
        if not self._use_t1:
            self._apply_ball_friction(step_dt)
        elif self.last_action is not None and self.last_action.action_type in (ActionType.KICK, ActionType.JOINT_POSITION):
            self._maybe_detect_ball_contact()
        self._maybe_detect_fall()

        if self.ball_position()[0] >= self.goal_position[0] + 0.1:
            if not self._video_followthrough:
                self.done = True
                self.status = SimulationStatus.FINISHED

        max_duration = float(self.config["simulation"]["max_duration"])
        if self.time >= max_duration:
            self.done = True
            self.status = SimulationStatus.FINISHED

        return self.get_state()

    def is_done(self) -> bool:
        """Return whether the episode has terminated."""

        return self.done

    def render_frame(self, camera: str | None = None) -> np.ndarray | None:
        """Render one BGR frame from a named camera (默认主相机)。"""

        if self.model is None or self.data is None:
            return None
        try:
            if self.renderer is None:
                self.renderer = mujoco.Renderer(self.model, height=480, width=640)
            camera_name = camera or self._render_camera
            camera_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_CAMERA, camera_name)
            if camera_id >= 0:
                self.renderer.update_scene(self.data, camera=camera_name)
            else:
                self.renderer.update_scene(self.data)
            rgb = self.renderer.render()
            # copy：MuJoCo 渲染缓冲可能非连续，OpenCV putText 需要可写连续数组
            frame = np.ascontiguousarray(rgb[:, :, ::-1], dtype=np.uint8).copy()
            if camera_name:
                # 左上角轻量机位标签，便于分屏对照
                cv2.putText(
                    frame,
                    camera_name,
                    (12, 28),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 0, 0),
                    3,
                    cv2.LINE_AA,
                )
                cv2.putText(
                    frame,
                    camera_name,
                    (12, 28),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (255, 255, 255),
                    1,
                    cv2.LINE_AA,
                )
            return frame
        except Exception as exc:
            self._render_error = str(exc)
            return None

    def render_recording_frame(self) -> np.ndarray | None:
        """按 `render_cameras` 水平拼接多机位画面（后视+侧视等）。"""

        cameras = self._render_cameras or [self._render_camera]
        if len(cameras) == 1:
            return self.render_frame(cameras[0])

        panels: list[np.ndarray] = []
        for camera_name in cameras:
            panel = self.render_frame(camera_name)
            if panel is None:
                return None
            panels.append(panel)
        return np.concatenate(panels, axis=1)

    def recording_frame_size(self) -> tuple[int, int]:
        """Return (width, height) for the configured recording layout."""

        n = max(1, len(self._render_cameras) if self._render_cameras else 1)
        return 640 * n, 480

    def close(self) -> None:
        """Release MuJoCo resources."""

        self.close_resources()
        self.closed = True

    def close_resources(self) -> None:
        """Close renderer and drop model handles."""

        if self.renderer is not None:
            self.renderer.close()
            self.renderer = None
        self.model = None
        self.data = None

    def _extract_joint_names(self, config: dict[str, Any]) -> list[str]:
        keyframes = config.get("keyframes", {})
        prepare = keyframes.get("PREPARE", {})
        positions = prepare.get("joint_positions", {})
        if not isinstance(positions, dict) or not positions:
            raise EnvironmentError("keyframes.PREPARE.joint_positions must define joints")
        return list(positions)

    def _build_joint_maps(self) -> None:
        assert self.model is not None
        self.joint_to_qpos = {}
        self.joint_to_qvel = {}
        self.joint_to_actuator = {}

        if self._use_t1:
            for name in T1_ACTUATOR_ORDER:
                actuator_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, name)
                if actuator_id < 0:
                    raise EnvironmentError(f"mujoco_actuator_missing: {name}")
                joint_id = int(self.model.actuator_trnid[actuator_id][0])
                self.joint_to_qpos[name] = int(self.model.jnt_qposadr[joint_id])
                self.joint_to_qvel[name] = int(self.model.jnt_dofadr[joint_id])
                self.joint_to_actuator[name] = actuator_id
        else:
            mapping = load_mujoco_joint_mapping(self.config)
            for joint_name in self.joint_names:
                mujoco_joint = mapping.get(joint_name, joint_name)
                joint_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, mujoco_joint)
                if joint_id < 0:
                    raise EnvironmentError(f"mujoco_joint_missing: {mujoco_joint}")
                self.joint_to_qpos[joint_name] = int(self.model.jnt_qposadr[joint_id])
                self.joint_to_qvel[joint_name] = int(self.model.jnt_dofadr[joint_id])

                actuator_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, f"act_{joint_name[-2:]}")
                if actuator_id < 0:
                    actuator_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_ACTUATOR, mujoco_joint)
                if actuator_id >= 0:
                    self.joint_to_actuator[joint_name] = actuator_id

        ball_joint_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, "ball_joint")
        if ball_joint_id < 0:
            ball_joint_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, "ball_free")
        if ball_joint_id < 0:
            ball_joint_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, "ball")
        if ball_joint_id < 0:
            raise EnvironmentError("mujoco_ball_joint_missing")
        self._ball_qpos_adr = int(self.model.jnt_qposadr[ball_joint_id])
        self._ball_qvel_adr = int(self.model.jnt_dofadr[ball_joint_id])

    def _cache_body_ids(self) -> None:
        assert self.model is not None
        self._torso_body_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "torso")
        if self._torso_body_id < 0:
            self._torso_body_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "Trunk")
        if self._torso_body_id < 0:
            raise EnvironmentError("mujoco_torso_body_missing")
        self._kick_foot_body_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "kick_foot")
        if self._kick_foot_body_id < 0:
            self._kick_foot_body_id = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "right_foot_link")

    def _initialize_scene(self, config: dict[str, Any]) -> None:
        assert self.model is not None and self.data is not None
        self.goal_position = [float(value) for value in config["goal"]["center"]]
        self.goal_width = float(config["goal"]["width"])
        self.goal_height = float(config["goal"]["height"])

        if self._use_t1 and self.model.nkey > 0:
            from project3_kick_control.control.t1_kick_targets import stable_squat_pose

            self.data.qpos[:] = self.model.key_qpos[0]
            self.data.qvel[:] = 0.0
            squat = stable_squat_pose(config)
            for index, name in enumerate(T1_ACTUATOR_ORDER):
                qpos_adr = self.joint_to_qpos[name]
                self.data.qpos[qpos_adr] = float(squat[index])
                qvel_adr = self.joint_to_qvel[name]
                self.data.qvel[qvel_adr] = 0.0
            self.data.ctrl[:] = squat
        else:
            prepare = config.get("keyframes", {}).get("PREPARE", {})
            prepare_positions = prepare.get("joint_positions", {})
            for joint_name in self.joint_names:
                qpos_adr = self.joint_to_qpos[joint_name]
                self.data.qpos[qpos_adr] = float(prepare_positions.get(joint_name, 0.0))
                qvel_adr = self.joint_to_qvel[joint_name]
                self.data.qvel[qvel_adr] = 0.0
                actuator_id = self.joint_to_actuator.get(joint_name)
                if actuator_id is not None:
                    self.data.ctrl[actuator_id] = float(prepare_positions.get(joint_name, 0.0))

        ball_position = [float(value) for value in config["ball"]["initial_position"]]
        # 仅当配置显式提供 radius 时校正 z；避免覆盖 placeholder 等场景的 initial_position.z。
        if "radius" in config.get("ball", {}):
            ball_position[2] = float(config["ball"]["radius"])
        self.data.qpos[self._ball_qpos_adr : self._ball_qpos_adr + 3] = ball_position
        self.data.qpos[self._ball_qpos_adr + 3 : self._ball_qpos_adr + 7] = [1.0, 0.0, 0.0, 0.0]
        self._set_ball_velocity([0.0, 0.0, 0.0])
        self._ball_anchor_pose = ball_position.copy()
        self._ball_anchor_quat = [1.0, 0.0, 0.0, 0.0]
        mujoco.mj_forward(self.model, self.data)
        if self._use_t1:
            self._settle_t1_pose()
            spawn = config.get("robot", {}).get("spawn_position")
            if isinstance(spawn, (list, tuple)) and len(spawn) >= 3:
                for axis in range(3):
                    self.data.qpos[axis] += float(spawn[axis])
                self._apply_t1_base_yaw(config)
                mujoco.mj_forward(self.model, self.data)
            self._t1_base_anchor = self.data.qpos[0:7].copy()
            mujoco.mj_forward(self.model, self.data)
        else:
            self._t1_base_anchor = None

    def _apply_t1_base_yaw(self, config: dict[str, Any]) -> None:
        """Rotate the floating base so the robot faces the configured kick direction."""

        if not config.get("robot", {}).get("face_goal"):
            return
        assert self.data is not None
        yaw_rad = math.radians(float(config.get("kick", {}).get("direction_deg", 0.0)))
        quat = yaw_quaternion_wxyz(yaw_rad)
        self.data.qpos[3:7] = quat

    def _settle_t1_pose(self, steps: int = 400) -> None:
        """Hold the squat ctrl briefly so the floating base settles on the ground."""

        assert self.model is not None and self.data is not None
        for _ in range(steps):
            mujoco.mj_step(self.model, self.data)
        self.data.qvel[:] = 0.0

    def _apply_t1_kinematic_joints(self) -> None:
        """Track joint-space keyframes with optional soft blending for natural motion."""

        assert self.model is not None and self.data is not None
        sim = self.config.get("simulation", {})
        blend = float(np.clip(float(sim.get("t1_kinematic_blend", 1.0)), 0.0, 1.0))

        for index, name in enumerate(T1_ACTUATOR_ORDER):
            actuator_id = self.joint_to_actuator.get(name)
            if actuator_id is None:
                continue
            qpos_adr = self.joint_to_qpos[name]
            qvel_adr = self.joint_to_qvel[name]
            target = float(self.data.ctrl[actuator_id])
            current = float(self.data.qpos[qpos_adr])
            new_q = blend * target + (1.0 - blend) * current
            self.data.qpos[qpos_adr] = new_q
            if blend >= 0.999:
                self.data.qvel[qvel_adr] = 0.0
            else:
                self.data.qvel[qvel_adr] *= max(0.0, 1.0 - 0.65 * blend)
        mujoco.mj_forward(self.model, self.data)

    def _apply_t1_base_anchor(self) -> None:
        """Keep the trunk upright while the kick leg moves (demo stability)."""

        assert self.data is not None and self._t1_base_anchor is not None
        sim = self.config.get("simulation", {})
        mode = str(sim.get("t1_base_anchor_mode", "hard")).lower()
        anchor = self._t1_base_anchor
        if mode == "soft":
            orient_blend = float(np.clip(float(sim.get("t1_base_orient_blend", 0.88)), 0.0, 1.0))
            self.data.qpos[0:3] = anchor[0:3]
            self.data.qpos[3:7] = orient_blend * anchor[3:7] + (1.0 - orient_blend) * self.data.qpos[3:7]
            self.data.qvel[0:3] = 0.0
            self.data.qvel[3:6] *= float(sim.get("t1_base_angular_damping", 0.35))
        else:
            self.data.qpos[0:7] = anchor
            self.data.qvel[0:6] = 0.0

    def _maybe_anchor_t1_ball_before_kick(self) -> None:
        """Hold the ball in place until the kick foot approaches (optional early release)."""

        if (
            not self._use_t1
            or self.contact_happened
            or self.model is None
            or self.data is None
            or self._ball_anchor_pose is None
            or self._ball_anchor_quat is None
        ):
            return

        sim = self.config.get("simulation", {})
        if bool(sim.get("t1_release_ball_on_forward_swing", False)):
            action = self.last_action
            if action is not None and kick_phase_allows_t1_ball_boost(action.action_id):
                return

        self.data.qpos[self._ball_qpos_adr : self._ball_qpos_adr + 3] = self._ball_anchor_pose
        self.data.qpos[self._ball_qpos_adr + 3 : self._ball_qpos_adr + 7] = self._ball_anchor_quat
        self._set_ball_velocity([0.0, 0.0, 0.0])

    def _maybe_detect_ball_contact(self) -> None:
        """Mark contact when MuJoCo reports foot-ball collision during T1 mode."""

        if self.contact_happened or self.model is None or self.data is None:
            return
        action = self.last_action
        if action is None or not kick_phase_allows_t1_ball_boost(action.action_id):
            return

        kick_leg = str(self.config.get("kick", {}).get("leg", "right"))
        for index in range(self.data.ncon):
            contact = self.data.contact[index]
            body1_id = int(self.model.geom_bodyid[contact.geom1])
            body2_id = int(self.model.geom_bodyid[contact.geom2])
            body1 = mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_BODY, body1_id) or ""
            body2 = mujoco.mj_id2name(self.model, mujoco.mjtObj.mjOBJ_BODY, body2_id) or ""
            if not is_kick_foot_ball_collision(body1, body2, kick_leg=kick_leg):
                continue
            self.contact_happened = True
            self._maybe_boost_t1_ball_on_contact()
            return

    def _maybe_boost_t1_ball_on_contact(self) -> None:
        """Add kick momentum after real foot-ball contact (T1 demo tuning)."""

        if (
            not self._use_t1
            or self._t1_contact_boost_applied
            or self.last_action is None
            or self.model is None
            or self.data is None
        ):
            return

        self._t1_contact_boost_applied = True
        kick = self.config.get("kick", {})
        # 优先用动作里的瞄准角（含 random_aim），避免与配置默认方向不一致。
        if self.last_action is not None:
            direction_rad = math.radians(float(self.last_action.kick_direction_deg))
        else:
            direction_rad = math.radians(float(kick.get("direction_deg", 0.0)))
        strength = float(kick.get("strength", 0.75))
        boost = 1.0 + 2.8 * strength
        velocity = self.data.qvel[self._ball_qvel_adr : self._ball_qvel_adr + 3]
        if is_chip_kick(self.config):
            params = chip_params(self.config)
            loft = math.radians(params["target_loft_deg"])
            z_boost = max(0.0, params["post_contact_z_boost"])
            impulse_scale = max(0.1, params["impulse_scale"])
            boost *= impulse_scale
            horizontal_scale = max(0.1, float(params.get("horizontal_impulse_scale", 1.0)))
            horizontal = boost * math.cos(loft) * horizontal_scale
            velocity[0] += horizontal * math.cos(direction_rad)
            velocity[1] += horizontal * math.sin(direction_rad)
            velocity[2] += boost * math.sin(loft) * z_boost
        else:
            velocity[0] += boost * math.cos(direction_rad)
            velocity[1] += boost * math.sin(direction_rad)
            velocity[2] = max(float(velocity[2]), 0.0)

    def _maybe_apply_kick_impulse(self, action: RobotAction) -> None:
        if self._use_t1:
            self._maybe_detect_ball_contact()
            return

        if self.contact_happened:
            return

        mock = self.config.get("mock", {})
        failure_mode = mock.get("failure_mode", "none")
        if failure_mode == "nan":
            self._set_ball_velocity([float("nan"), 0.0, 0.0])
            self.failure_reason = "mujoco_nan_failure"
            self.status = SimulationStatus.FAILED
            self.done = True
            return
        if failure_mode == "no_contact":
            self.failure_reason = "mujoco_no_contact"
            return

        success_probability = float(mock.get("success_probability", 1.0))
        if self.rng.random() > success_probability:
            self.failure_reason = "mujoco_contact_probability_miss"
            return

        self.contact_happened = True
        direction_noise = self.rng.gauss(0.0, float(mock.get("direction_noise_deg", 0.0)))
        direction_rad = math.radians(float(action.kick_direction_deg) + direction_noise)
        base_speed = 0.4 + 2.4 * float(action.kick_strength)
        speed = max(0.0, base_speed + self.rng.gauss(0.0, float(mock.get("speed_noise_std", 0.0))))
        if is_chip_kick(self.config):
            loft = math.radians(chip_params(self.config)["target_loft_deg"])
            self._set_ball_velocity(
                [
                    speed * math.cos(direction_rad) * math.cos(loft),
                    speed * math.sin(direction_rad) * math.cos(loft),
                    speed * math.sin(loft),
                ]
            )
        else:
            self._set_ball_velocity(
                [
                    speed * math.cos(direction_rad),
                    speed * math.sin(direction_rad),
                    0.0,
                ]
            )

    def _apply_ball_friction(self, dt: float) -> None:
        friction = float(self.config.get("mock", {}).get("ball_friction", 0.08))
        decay = max(0.0, 1.0 - friction * dt)
        velocity = self.data.qvel[self._ball_qvel_adr : self._ball_qvel_adr + 3]
        velocity[0] *= decay
        velocity[1] *= decay
        velocity[2] *= decay

    def _maybe_detect_fall(self) -> None:
        if self.robot_fell or self.model is None or self.data is None:
            return
        if self._use_t1:
            min_height = float(self.config.get("simulation", {}).get("t1_fall_height", 0.30))
            if float(self.data.xpos[self._torso_body_id][2]) < min_height:
                self.robot_fell = True
                self.failure_reason = "mujoco_robot_fell"
                self.status = SimulationStatus.FAILED
                self.done = True
            return
        mock = self.config.get("mock", {})
        if mock.get("failure_mode") == "fall" or self.rng.random() < float(mock.get("fall_probability", 0.0)) * 0.001:
            self.robot_fell = True
            self.failure_reason = "mujoco_robot_fell"
            self.status = SimulationStatus.FAILED
            self.done = True

    def _foot_ball_distance(self) -> float:
        assert self.data is not None
        if self._kick_foot_body_id >= 0:
            foot = self.data.xpos[self._kick_foot_body_id]
        else:
            foot = self.data.xpos[self._torso_body_id]
        ball = self.data.qpos[self._ball_qpos_adr : self._ball_qpos_adr + 3]
        return float(np.linalg.norm(foot - ball))

    def _kick_foot_near_ground(self) -> bool:
        assert self.data is not None
        if self._kick_foot_body_id < 0:
            return True
        return float(self.data.xpos[self._kick_foot_body_id][2]) < 0.08

    def ball_position(self) -> list[float]:
        assert self.data is not None
        return self.data.qpos[self._ball_qpos_adr : self._ball_qpos_adr + 3].tolist()

    def _set_ball_velocity(self, velocity: list[float]) -> None:
        assert self.data is not None
        self.data.qvel[self._ball_qvel_adr : self._ball_qvel_adr + 3] = velocity


def resolve_model_path(config: dict[str, Any]) -> Path:
    """Resolve and validate the configured MuJoCo model path."""

    path_str = str(config["robot"]["model_path"]).strip()
    if not path_str:
        raise EnvironmentError("mujoco_model_missing: robot.model_path is empty")
    path = Path(path_str)
    if not path.is_absolute():
        path = REPO_ROOT / path
    if not path.exists():
        raise EnvironmentError(f"mujoco_model_missing: model file not found: {path}")
    return path


def load_mujoco_joint_mapping(config: dict[str, Any]) -> dict[str, str]:
    """Load optional placeholder-to-MuJoCo joint name mapping."""

    mapping_path = str(config["robot"].get("joint_mapping_path", "")).strip()
    if not mapping_path:
        return {}
    path = Path(mapping_path)
    if not path.is_absolute():
        path = REPO_ROOT / path
    if not path.exists():
        return {}

    payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    explicit = payload.get("mujoco_joint_names", {})
    if isinstance(explicit, dict) and explicit:
        return {str(key): str(value) for key, value in explicit.items()}
    return {}

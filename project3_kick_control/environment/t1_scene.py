"""Booster T1 MJCF scene composition and actuator constants."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import mujoco

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_T1_XML = PACKAGE_ROOT / "models" / "booster_t1" / "t1.xml"
DEFAULT_FIELD_SCENE = PACKAGE_ROOT / "models" / "field" / "scene.xml"
LEGACY_FIELD_SCENE = REPO_ROOT / "球场环境" / "scene.xml"

T1_ACTUATOR_ORDER: tuple[str, ...] = (
    "AAHead_yaw",
    "Head_pitch",
    "Left_Shoulder_Pitch",
    "Left_Shoulder_Roll",
    "Left_Elbow_Pitch",
    "Left_Elbow_Yaw",
    "Right_Shoulder_Pitch",
    "Right_Shoulder_Roll",
    "Right_Elbow_Pitch",
    "Right_Elbow_Yaw",
    "Waist",
    "Left_Hip_Pitch",
    "Left_Hip_Roll",
    "Left_Hip_Yaw",
    "Left_Knee_Pitch",
    "Left_Ankle_Pitch",
    "Left_Ankle_Roll",
    "Right_Hip_Pitch",
    "Right_Hip_Roll",
    "Right_Hip_Yaw",
    "Right_Knee_Pitch",
    "Right_Ankle_Pitch",
    "Right_Ankle_Roll",
)


def resolve_t1_xml_path(config: dict[str, Any]) -> Path:
    """Resolve Booster T1 t1.xml from config and known fallback locations."""

    configured = str(config.get("robot", {}).get("model_path", "")).strip()
    candidates: list[Path] = []
    if configured:
        path = Path(configured)
        candidates.append(path if path.is_absolute() else REPO_ROOT / path)

    env_root = os.environ.get("T1_MODEL_ROOT", "").strip()
    if env_root:
        candidates.append(Path(env_root) / "t1.xml")

    candidates.extend(
        [
            DEFAULT_T1_XML,
            Path("E:/T1/assets/mujoco_menagerie/booster_t1/t1.xml"),
            Path("/mnt/e/T1/assets/mujoco_menagerie/booster_t1/t1.xml"),
        ]
    )

    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()

    searched = "\n  ".join(str(item) for item in candidates)
    raise FileNotFoundError(
        "Booster T1 t1.xml not found. Set robot.model_path or T1_MODEL_ROOT.\n"
        f"Searched:\n  {searched}\n"
        "Also run: bash scripts/setup_t1_assets.sh"
    )


def compose_t1_kick_scene_xml(t1_xml_path: Path, config: dict[str, Any]) -> str:
    """Inject floor, ball, goal and side camera into the menagerie T1 XML."""

    robot_xml = t1_xml_path.read_text(encoding="utf-8")
    ball_cfg = config.get("ball", {})
    goal_cfg = config.get("goal", {})

    ball_pos = ball_cfg.get("initial_position", [0.35, -0.08, 0.11])
    ball_radius = float(ball_cfg.get("radius", 0.05))
    ball_mass = float(ball_cfg.get("mass", 0.43))

    goal_center = goal_cfg.get("center", [3.0, 0.0, 0.0])
    goal_width = float(goal_cfg.get("width", 2.6))
    goal_height = float(goal_cfg.get("height", 1.8))
    goal_post_radius = float(goal_cfg.get("post_radius", 0.05))

    render_cfg = config.get("simulation", {})
    cam_name = str(render_cfg.get("render_camera", "side"))
    cam_pos = render_cfg.get("render_camera_pos", [1.2, -3.2, 1.4])
    cam_xyaxes = render_cfg.get("render_camera_xyaxes", [1, 0, 0, 0, 0.35, 1])

    floor = """
    <geom name="floor" type="plane" size="0 0 0.05" pos="0 0 0"
          rgba="0.2 0.3 0.4 1" condim="3"/>
"""
    camera = (
        f'    <camera name="{cam_name}" pos="{cam_pos[0]} {cam_pos[1]} {cam_pos[2]}" '
        f'xyaxes="{" ".join(str(v) for v in cam_xyaxes)}"/>\n'
    )
    ball = f"""
    <body name="ball" pos="{ball_pos[0]} {ball_pos[1]} {ball_pos[2]}">
      <freejoint name="ball_joint"/>
      <geom name="ball_geom" type="sphere" size="{ball_radius}" mass="{ball_mass}"
            rgba="1 1 1 1" solimp="0.9 0.99 0.001" solref="0.02 1"/>
    </body>
"""
    half_width = goal_width / 2.0
    gx, gy, gz = goal_center
    goal = f"""
    <body name="goal_post_left" pos="{gx} {gy - half_width} {gz + goal_height / 2.0}">
      <geom name="goal_post_left_geom" type="cylinder" size="{goal_post_radius} {goal_height / 2.0}"
            rgba="1 0 0 0.5" contype="0" conaffinity="0"/>
    </body>
    <body name="goal_post_right" pos="{gx} {gy + half_width} {gz + goal_height / 2.0}">
      <geom name="goal_post_right_geom" type="cylinder" size="{goal_post_radius} {goal_height / 2.0}"
            rgba="1 0 0 0.5" contype="0" conaffinity="0"/>
    </body>
    <body name="goal_crossbar" pos="{gx} {gy} {gz + goal_height}">
      <geom name="goal_crossbar_geom" type="cylinder" size="{goal_post_radius} {half_width}"
            rgba="1 0 0 0.5" contype="0" conaffinity="0" euler="0 0 1.5708"/>
    </body>
"""
    injection = floor + camera + ball + goal
    if "</worldbody>" in robot_xml:
        return robot_xml.replace("</worldbody>", injection + "\n  </worldbody>")
    return robot_xml.replace("</mujoco>", f"<worldbody>\n{injection}\n</worldbody>\n</mujoco>")


def field_ball_xml(config: dict[str, Any]) -> str:
    """Single-sphere ball for field scene (matches stable kick tuning, no extra colliders)."""

    ball_cfg = config.get("ball", {})
    ball_pos = ball_cfg.get("initial_position", [0.20, -0.08, 0.055])
    radius = float(ball_cfg.get("radius", 0.05))
    mass = float(ball_cfg.get("mass", 0.43))
    z = radius
    return f"""    <body name="ball" pos="{ball_pos[0]} {ball_pos[1]} {z}">
      <freejoint name="ball_free"/>
      <geom name="ball_geom" type="sphere" size="{radius}" mass="{mass}"
            rgba="1 1 1 1" solimp="0.9 0.99 0.001" solref="0.02 1"/>
    </body>"""


def inject_field_ball(scene_xml: str, config: dict[str, Any]) -> str:
    """Replace field ball placeholder with config-driven single-sphere ball."""

    ball_block = field_ball_xml(config) + "\n"
    if "<!-- BALL_INJECT -->" in scene_xml:
        return scene_xml.replace("<!-- BALL_INJECT -->", ball_block)

    pattern = re.compile(r"    <!-- Ball pose.*?    </body>\s*\n", re.DOTALL)
    if pattern.search(scene_xml):
        return pattern.sub(ball_block, scene_xml)

    return scene_xml.replace("</worldbody>", ball_block + "  </worldbody>")


def resolve_field_scene_path(config: dict[str, Any]) -> Path | None:
    """Return field MJCF path when simulation.field_scene is enabled."""

    simulation = config.get("simulation", {})
    if not simulation.get("field_scene"):
        return None

    configured = str(simulation.get("field_scene_path", "")).strip()
    candidates: list[Path] = []
    if configured:
        path = Path(configured)
        candidates.append(path if path.is_absolute() else REPO_ROOT / path)
    candidates.extend([DEFAULT_FIELD_SCENE, LEGACY_FIELD_SCENE])

    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()
    return None


def _apply_t1_model_options(model: mujoco.MjModel, config: dict[str, Any]) -> mujoco.MjModel:
    model.opt.timestep = float(config.get("simulation", {}).get("timestep", 0.002))
    kp_scale = float(config.get("simulation", {}).get("t1_kp_scale", 3.0))
    if kp_scale != 1.0:
        for index in range(model.nu):
            model.actuator_gainprm[index][0] *= kp_scale
            model.actuator_biasprm[index][1] *= kp_scale
    return model


def load_t1_field_kick_model(config: dict[str, Any]) -> mujoco.MjModel:
    """Load T1 on the M-Field soccer arena (project field scene or 球场环境)."""

    t1_xml_path = resolve_t1_xml_path(config)
    assets_dir = t1_xml_path.parent / "assets"
    if not assets_dir.is_dir() or not any(assets_dir.glob("*.stl")):
        raise FileNotFoundError(
            f"Booster T1 mesh assets missing under {assets_dir}. "
            "Run: bash scripts/setup_t1_assets.sh"
        )

    scene_path = resolve_field_scene_path(config)
    if scene_path is None:
        raise FileNotFoundError(
            "Field scene not found. Expected "
            f"{DEFAULT_FIELD_SCENE} or enable simulation.field_scene_path."
        )

    scene_xml = scene_path.read_text(encoding="utf-8")
    scene_xml = scene_xml.replace("../booster_t1/t1.xml", "t1.xml")
    scene_xml = inject_field_ball(scene_xml, config)

    old_cwd = os.getcwd()
    try:
        os.chdir(str(t1_xml_path.parent))
        model = mujoco.MjModel.from_xml_string(scene_xml)
    finally:
        os.chdir(old_cwd)

    return _apply_t1_model_options(model, config)


def load_t1_kick_model(config: dict[str, Any]) -> mujoco.MjModel:
    """Load composed Booster T1 kick scene (requires mesh assets beside t1.xml)."""

    if resolve_field_scene_path(config) is not None:
        return load_t1_field_kick_model(config)

    t1_xml_path = resolve_t1_xml_path(config)
    assets_dir = t1_xml_path.parent / "assets"
    if not assets_dir.is_dir() or not any(assets_dir.glob("*.stl")):
        raise FileNotFoundError(
            f"Booster T1 mesh assets missing under {assets_dir}. "
            "Run: bash scripts/setup_t1_assets.sh"
        )

    xml = compose_t1_kick_scene_xml(t1_xml_path, config)
    old_cwd = os.getcwd()
    try:
        os.chdir(str(t1_xml_path.parent))
        model = mujoco.MjModel.from_xml_string(xml)
    finally:
        os.chdir(old_cwd)

    return _apply_t1_model_options(model, config)


def is_booster_t1_config(config: dict[str, Any]) -> bool:
    """Return True when config requests the full Booster T1 model."""

    robot = config.get("robot", {})
    if str(robot.get("model_kind", "")).lower() in {"booster_t1", "t1"}:
        return True
    path = str(robot.get("model_path", "")).lower()
    return path.endswith("t1.xml") or "booster_t1" in path

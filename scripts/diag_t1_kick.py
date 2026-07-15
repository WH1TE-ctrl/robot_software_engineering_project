"""Quick T1 kick diagnostic (foot-ball distance, contact, ball speed)."""

from __future__ import annotations

import numpy as np

from common.config_loader import load_config
from common.interfaces import TaskCommand
from project3_kick_control.control.kick_fsm import KickState, KickStateMachine
from project3_kick_control.control.t1_kick_controller import T1KickController
from project3_kick_control.environment.mujoco_env import MujocoKickEnvironment
from project3_kick_control.environment.t1_scene import T1_ACTUATOR_ORDER


def main() -> None:
    cfg = load_config("project3_kick_control/configs/t1_kick.yaml")
    env = MujocoKickEnvironment()
    state = env.reset(cfg, 42)
    fsm = KickStateMachine(cfg)
    ctrl = T1KickController(cfg)
    ctrl.reset(state)
    cmd = TaskCommand(
        command_id="diag",
        timestamp=0.0,
        command_type="KICK",
        kick_leg="right",
        kick_direction_deg=0.0,
        kick_strength=0.75,
        target_position=[4, 0, 0],
        timeout=8.0,
    )
    fsm.start(cmd)
    dt = float(cfg["simulation"]["timestep"])
    last_state = None
    max_ball_speed = 0.0

    for _ in range(int(8.0 / dt)):
        fsm.update(state, dt)
        action = ctrl.compute_action(
            fsm_state=fsm.state,
            phase_time=fsm.state_elapsed,
            world_state=state,
            command=cmd,
        )
        env.apply_action(action)
        state = env.step(dt)
        max_ball_speed = max(max_ball_speed, float(np.linalg.norm(state.ball_velocity)))

        if fsm.state.value != last_state:
            foot = env.data.xpos[env._kick_foot_body_id]
            ball = np.array(state.ball_position)
            dist = float(np.linalg.norm(foot - ball))
            print(
                f"TRANSITION t={state.timestamp:.3f} -> {fsm.state.value} "
                f"dist={dist:.3f} foot={foot.round(3)} ball={ball.round(3)} "
                f"torso_z={state.torso_position[2]:.3f}"
            )
            last_state = fsm.state.value

        if fsm.state == KickState.CONTACT and abs(fsm.state_elapsed - 0.06) < dt:
            foot = env.data.xpos[env._kick_foot_body_id]
            ball = np.array(state.ball_position)
            print(
                " end contact dist",
                round(float(np.linalg.norm(foot - ball)), 3),
                "ball_vel",
                [round(v, 3) for v in state.ball_velocity],
            )

        if fsm.state == KickState.FORWARD_SWING and fsm.state_elapsed >= float(cfg["timing"]["forward_swing"]) - dt:
            names = list(T1_ACTUATOR_ORDER)
            for joint_name in ("Right_Hip_Pitch", "Right_Knee_Pitch", "Right_Ankle_Pitch"):
                index = names.index(joint_name)
                print(
                    joint_name,
                    "act",
                    round(state.joint_positions[index], 3),
                    "des",
                    round(action.target_positions[index], 3),
                )
            print(" forward foot", env.data.xpos[env._kick_foot_body_id].round(3))

        if fsm.is_terminal() or env.is_done():
            break

    print(
        "contact_happened",
        env.contact_happened,
        "max_ball_speed",
        round(max_ball_speed, 3),
        "final ball",
        [round(v, 3) for v in state.ball_position],
        "torso_z",
        round(state.torso_position[2], 3),
    )
    env.close()


if __name__ == "__main__":
    main()

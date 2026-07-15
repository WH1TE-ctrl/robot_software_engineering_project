# Batch Kick Evaluation Summary

- Environment: `mujoco`
- Config: `project3_kick_control/configs/default_kick.yaml`
- Total trials: 3

## Success Rates

- contact_success: 0/3 (0.0%)
- direction_success: 0/3 (0.0%)
- goal_success: 0/3 (0.0%)
- stability_success: 0/3 (0.0%)
- overall_success: 0/3 (0.0%)

## Metrics

- direction_error_deg: mean=180.000, std=0.000, min=180.000, max=180.000
- maximum_ball_speed: mean=0.000, std=0.000, min=0.000, max=0.000
- ball_distance: mean=0.000, std=0.000, min=0.000, max=0.000
- recovery_time: mean=0.000, std=0.000, min=0.000, max=0.000

## Failure Breakdown

- mujoco_model_missing: robot.model_path is empty: 3

## Exceptions

- trial-0001: EnvironmentError - mujoco_model_missing: robot.model_path is empty
- trial-0002: EnvironmentError - mujoco_model_missing: robot.model_path is empty
- trial-0003: EnvironmentError - mujoco_model_missing: robot.model_path is empty

# project6_vision_state — 视觉与世界状态估计

**课程模块**：视觉与世界状态估计  
**本项目状态**：未实现（接口预留）

## 规划说明

若后续实现，建议：

- 相机仿真或真实图像输入
- 球/球门/对手检测 → 更新 `WorldState.ball_position` 等字段
- 与 `project3_kick_control` 控制器解耦：视觉模块只写 `WorldState`

## 当前 WorldState 字段（可扩展）

| 字段 | 说明 |
|------|------|
| `ball_position` | 球位置 [x, y, z] |
| `ball_velocity` | 球速度 |
| `robot_pose` | 机器人位姿 |
| `joint_positions` | 关节角 |

可选扩展：`vision_detections`、`confidence`、`timestamp` 等（小版本兼容新增）。

## 相关文档

[`docs/04_接口说明文档.md`](../docs/04_接口说明文档.md)

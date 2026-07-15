# project5_command_task — 外部指令与定位球

**课程模块**：外部指令与定位球  
**本项目状态**：部分预留

## 已实现能力

| 能力 | 实现 |
|------|------|
| STOP 指令 | `TaskCommand.type = STOP`，集成测试通过 |
| RESET 指令 | `TaskCommand.type = RESET`，集成测试通过 |
| 可调踢球方向 | `kick.direction_deg` 配置 |
| 可调踢球力度 | `kick.strength` 配置 |
| 固定球位初始化 | Mock/MuJoCo reset 支持 |

## 未实现（扩展）

- ROS2 话题订阅 → `TaskCommand` 转换
- Booster SDK 外部指令接入
- 动态定位球（球位置随机/视觉检测）

## 相关接口

见 [`docs/04_接口说明文档.md`](../docs/04_接口说明文档.md) 中 `TaskCommand` 定义。

## ROS2 扩展原则（README 第 26 节）

- ROS2 消息 → `TaskCommand`
- 机器人状态 → `WorldState`
- `RobotAction` → ROS2 控制消息
- 基础控制器不直接依赖 ROS2

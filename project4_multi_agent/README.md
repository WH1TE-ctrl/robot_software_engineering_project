# project4_multi_agent — 多机器人协作

**课程模块**：多机器人协作  
**本项目状态**：未实现（留作课程扩展）

## 规划说明

若后续实现，建议：

- 扩展 `WorldState` 支持多机器人 ID 与相对位姿
- 定义协作任务协议（传球、盯人、站位）
- 在 MuJoCo 场景中加载多个 T1 实例
- 评估指标扩展为多 agent 协作成功率

## 接口预留

当前 `TaskCommand` 与 `WorldState` 可按 `robot_id` 字段扩展，无需破坏现有单机器人流程。

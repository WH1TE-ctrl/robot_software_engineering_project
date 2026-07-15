# project1_dance — 舞蹈动作重定向

**课程模块**：舞蹈动作重定向项目  
**本项目状态**：未实现（留作课程扩展）

## 规划说明

若后续实现，建议：

- 从人体动作捕捉或关键帧序列读取目标姿态
- 通过 IK 或优化将动作重定向到 Booster T1 关节空间
- 复用 `common/interfaces.py` 中的 `RobotAction` 输出格式
- 与 `project3_kick_control` 的 Quintic 轨迹模块共享插值逻辑

## 依赖关系

```text
motion capture / keyframes
  → retargeting module
  → RobotAction
  → Mock/MuJoCo Environment
```

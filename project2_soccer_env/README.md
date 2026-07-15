# project2_soccer_env — 足球仿真平台

**课程模块**：足球仿真平台  
**本项目状态**：部分集成于 `project3_kick_control`

## 实际实现路径

| 组件 | 路径 |
|------|------|
| Mock 环境 | `../../project3_kick_control/environment/mock_env.py` |
| MuJoCo 环境 | `../../project3_kick_control/environment/mujoco_env.py` |
| M-Field 球场 | `../../project3_kick_control/environment/t1_scene.py` |
| 占位场景 XML | `../../project3_kick_control/models/` |
| Booster T1 模型 | `../../project3_kick_control/models/booster_t1/` |

## 环境特性

- Mock：2D 简化动力学，无 MuJoCo 依赖，P0 验收优先
- MuJoCo 占位：简化人形 + 球 + 球门
- T1 全模型：23 关节 Booster T1 + STL 网格
- M-Field：草地纹理、边线、球门，配置 `t1_kick_field.yaml`

## 运行示例

```bash
bash scripts/run_mock_demo.sh
bash scripts/run_mujoco_demo.sh
bash scripts/run_t1_field_demo.sh
```

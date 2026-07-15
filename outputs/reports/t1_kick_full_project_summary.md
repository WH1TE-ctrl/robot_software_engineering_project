# Booster T1 踢球仿真优化 — 完整项目总结

> **项目路径**：`E:\tt1`  
> **会话日期**：2026-07-14  
> **涉及模块**：挑射（chip）+ 平射（field flat kick）  
> **演示视频**：`outputs/videos/chip_batch/`、`outputs/videos/field_batch/`

---

## 1. 你做了什么（总览）

本次工作围绕 Booster T1 在 MuJoCo 球场仿真中的踢球动作，分两条线并行推进：

| 阶段 | 任务 | 主要产出 |
|------|------|----------|
| **A. 挑射优化** | 让 chip 动作更真实、抛物线明显、空中过门 | `t1_chip_kick.yaml` + 3 段分屏视频 |
| **B. 平射优化** | 面向球门站位、全身协同、30 段战术站位视频 | `t1_kick_field.yaml` + 30 段分屏视频 |
| **C. 评估改进** | 穿过球门即算进球 | `ball_crossed_goal_mouth()` 穿门判定 |
| **D. 站位体系** | 12 档战术位置（中场/前腰/前锋/边锋 × 左中右） | `spawn_presets` + `role` 标签 |

**核心思路**：姿态驱动踢球力学 → 阶段门控触球冲量 → 触球前锁球/触球后收腿 → 面向球门自动瞄准 → 穿门轨迹判定进球。

---

## 2. 完整时间线

```mermaid
flowchart TB
    subgraph chip [挑射 Chip]
        C1[动作真实感优化] --> C2[球未踢先飞]
        C2 --> C3[挑射弧度不明显]
        C3 --> C4[踢球前球就动]
        C4 --> C5[空中进门 + 换站位]
        C5 --> C6[面向球门中心踢]
    end
    subgraph flat [平射 Field]
        F1[平射面向球门 + 全身协同] --> F2[30段视频 + 进球率统计]
        F2 --> F3[加大偏移 + 远近不一]
        F3 --> F4[穿过球门算进球]
        F4 --> F5[12档战术站位 30段视频]
    end
    C6 --> F1
```

---

## 3. 挑射（Chip）部分

### 3.1 目标

- 摆腿过程可读：移重心 → 抬腿 → 后摆 → 鞭打 → 触球 → 随摆 → 回稳
- 峰高 0.8–1.5 m，空中过门，低于 1.8 m 横梁
- 不破坏 Mock 主线与平踢 FSM

### 3.2 主要改动

| 文件 | 改动 |
|------|------|
| `control/t1_kick_targets.py` | chip 各阶段全身协同（支撑腿、手臂、躯干、收腿） |
| `configs/t1_chip_kick.yaml` | 时序、chip 参数、站位、`face_goal` |
| `environment/mujoco_env.py` | 触球门控、锁球、收腿、基座 yaw |
| `control/kick_aim.py` | 面向球门瞄准、球位坐标变换 |
| `evaluation/batch_runner.py` | preset 轮换 + `configure_t1_spawn_facing_goal` |

### 3.3 挑射遇到的问题与解法

| # | 问题 | 根因 | 解法 | 结果 |
|---|------|------|------|------|
| 1 | 第二个视频「还没踢就飞」 | `SHIFT_WEIGHT` 蹭球即触发全额冲量 | 冲量仅在 `FORWARD_SWING`/`CONTACT` + 踢球脚；移重心时踢球腿后收 | 触球 ~1.85s |
| 2 | 挑射弧度不明显 | 脚继续前扫压球；水平冲量过大 | 触球后收腿 + `horizontal_impulse_scale: 0.78` + 提高 loft/踝角 | 峰高 1.35 m |
| 3 | 踢球前球就动 | 摆腿物理蹭球 | `_maybe_anchor_t1_ball_before_kick()` 触球前钉住球位 | 触球前速度归零 |
| 4 | 过门偏低/贴地 | spawn 距球门太远 (~6.8 m) | 前移 spawn 至 x≈4.3 | 过门高度 ~1.05 m |
| 5 | 侧身不瞄准 | `direction_deg` 固定 0° | `face_goal` + 基座 yaw + 机器人系 `ball_offset` | 三档侧身均对准球门中心 |

### 3.4 挑射验收

| 指标 | 优化前 | 最终 |
|------|--------|------|
| 峰高 | 2.74 m（飞横梁）→ 不稳定 | **1.35 m**（三局一致） |
| 触球时刻 | 0.5 s（误触） | **~1.85 s** |
| 过门高度 | ~0.5 m（贴地） | **~1.05 m（空中）** |
| chip_success | — | **3/3** |

**视频**：`outputs/videos/chip_batch/t1_chip_kick_01~03.mp4`

---

## 4. 平射（Field Flat Kick）部分

### 4.1 目标

- 机器人初始站位面向球门，动作更仿真
- 生成 30 段演示视频并统计进球率
- 站位差异在视频中清晰可见

### 4.2 主要改动

| 文件 | 改动 |
|------|------|
| `configs/t1_kick_field.yaml` | `face_goal`、12 档 `spawn_presets`（含 `label`）、`kick.flat.enabled` |
| `control/t1_kick_targets.py` | `_enhance_flat_pose()` 轻量全身协同（可选开关） |
| `control/kick_aim.py` | `flat_params()`、`is_flat_kick_enhanced()`；瞄准从球位指向球门 |
| `evaluation/batch_runner.py` | 支持 `spawn_presets` + 传递 `spawn_preset_label` |
| `scripts/run_t1_field_video_batch.py` | 输出 `role`、进球率汇总 JSON |

### 4.3 平射遇到的问题与解法

| # | 问题 | 根因 | 解法 | 结果 |
|---|------|------|------|------|
| 1 | 机器人不面向球门 | 原点在 (0,0)，固定朝 +x | 复用 chip 的 `face_goal` + `_apply_t1_base_yaw` | 侧身自动转向 |
| 2 | 动作机械 | 平踢仅踢腿关节 | `kick.flat.enabled: true` 开启支撑腿/手臂协同 | 摆腿更自然 |
| 3 | 30 视频站位变化不明显 | 仅 3~6 档近似站位 | 扩展为 **12 档战术位置** | 远近+左右差异显著 |
| 4 | 进球率 0%（终态判定） | 球穿过球门后继续滚出球门区 | 新增 `ball_crossed_goal_mouth()` 穿门判定 | **30/30 = 100%** |
| 5 | 侧向站位瞄准偏差 | 从 spawn 而非球位计算方向 | 先放球再按球位→球门中心算 `direction_deg` | 踢球方向更准 |

### 4.4 12 档战术站位（当前配置）

| 战术位置 | 左 | 中 | 右 | 球距门线约 |
|----------|----|----|-----|-----------|
| **中场** | (3.90, +1.20) | (4.00, 0) | (3.90, -1.20) | 2.7–2.9 m |
| **前腰** | (4.85, +1.10) | (5.00, 0) | (4.85, -1.10) | 1.7–1.9 m |
| **前锋** | (5.75, +0.90) | (6.00, 0) | (5.75, -0.90) | 0.7–1.0 m |
| **边锋** | (4.60, +1.30) | (5.15, 0) | (4.60, -1.30) | 1.6–2.2 m |

30 段视频 = 12 档 × 2.5 轮（`seed % 12` 轮换）。

### 4.5 平射验收

| 指标 | 数值 |
|------|------|
| 视频数量 | **30** |
| 进球率（穿门判定） | **30/30 (100%)** |
| 整体成功率 | **30/30 (100%)** |
| 机器人跌倒 | **0** |

**视频**：`outputs/videos/field_batch/t1_kick_field_01~30.mp4`  
**统计**：`outputs/videos/field_batch/field_batch_summary.json`（含 `role` 字段）

---

## 5. 核心技术创新点

### 5.1 触球物理门控（`mujoco_env.py`）

```
摆腿阶段 → 锁球 + 拒绝冲量
FORWARD_SWING / CONTACT + 踢球脚碰撞 → 施加冲量 + 收腿 + 释放球
```

| 机制 | 函数 |
|------|------|
| 阶段门控 | `kick_phase_allows_t1_ball_boost()` |
| 脚部门控 | `is_kick_foot_ball_collision()` |
| 触球前锁球 | `_maybe_anchor_t1_ball_before_kick()` |
| 触球后收腿 | `_snap_t1_kick_leg_after_contact()` |
| 基座朝向 | `_apply_t1_base_yaw()` |

### 5.2 面向球门体系（`kick_aim.py`）

1. 从 spawn 估算初始朝向 → 放置足球（机器人系 `ball_offset`）
2. 从**球位**计算指向球门中心的 `direction_deg`
3. 按最终踢球方向重设 yaw 并更新球位
4. `batch_runner` 中 preset 只设 spawn/offset，由 `configure_t1_spawn_facing_goal` 统一计算

### 5.3 穿门进球判定（`metrics.py`）

- **旧规则**：仿真结束时球在门框内 → 侧向站位几乎全判 OUT
- **新规则**：`ball_crossed_goal_mouth()` 检测轨迹穿过门线平面且 y/z 在门框内 → 符合「穿过球门就算进球」

---

## 6. 改动文件清单

| 文件 | 挑射 | 平射 | 评估 |
|------|:----:|:----:|:----:|
| `control/t1_kick_targets.py` | ✓ | ✓ | |
| `control/kick_aim.py` | ✓ | ✓ | |
| `configs/t1_chip_kick.yaml` | ✓ | | |
| `configs/t1_kick_field.yaml` | | ✓ | |
| `environment/mujoco_env.py` | ✓ | ✓ | |
| `evaluation/batch_runner.py` | ✓ | ✓ | |
| `evaluation/metrics.py` | | | ✓ |
| `evaluation/evaluator.py` | | | ✓ |
| `adapters/mujoco_adapter.py` | | | ✓ |
| `scripts/run_t1_field_video_batch.py` | | ✓ | ✓ |
| `scripts/run_t1_chip_video_batch.py` | ✓ | | |
| `tests/unit/test_kick_aim.py` | ✓ | ✓ | |
| `tests/unit/test_metrics.py` | | | ✓ |
| `tests/unit/test_t1_ball_contact_gate.py` | ✓ | | |
| `tests/unit/test_chip_kick.py` | ✓ | | |

---

## 7. 约束遵守情况

| 约束 | 状态 |
|------|------|
| 不破坏 P0 Mock 主线（`default_kick.yaml`） | ✓ 平踢增强需 `flat.enabled` 显式开启 |
| 不重构平踢 FSM | ✓ 仅扩展目标姿态与时序 |
| 最小 diff | ✓ 优先改配置与目标生成 |
| 视频分屏 `behind + side_wide` | ✓ chip 与 field 均已配置 |
| 不接 ROS2 / 真机 / RL | ✓ |

---

## 8. 常用命令

```bash
# 挑射 3 段视频
py -3.10 scripts/run_t1_chip_video_batch.py --count 3 --seed-start 42

# 平射 30 段战术站位视频 + 进球率统计
py -3.10 scripts/run_t1_field_video_batch.py --count 30 --seed-start 42

# 相关单测（需 Python 3.10）
py -3.10 -m pytest tests/unit/test_kick_aim.py tests/unit/test_chip_kick.py \
  tests/unit/test_t1_ball_contact_gate.py tests/unit/test_metrics.py -q
```

---

## 9. 产出物索引

| 类型 | 路径 |
|------|------|
| 挑射视频 | `outputs/videos/chip_batch/t1_chip_kick_01~03.mp4` |
| 平射视频 | `outputs/videos/field_batch/t1_kick_field_01~30.mp4` |
| 平射统计 | `outputs/videos/field_batch/field_batch_summary.json` |
| 挑射会话总结 | `outputs/reports/t1_chip_kick_optimization_summary.md` |
| **本文档** | `outputs/reports/t1_kick_full_project_summary.md` |

---

## 10. 结论

你从「演示级摆腿 + 脚本冲量踢球」出发，通过多轮反馈迭代，完成了：

1. **挑射**：全身协同姿态、触球阶段门控、锁球/收腿、面向球门、空中过门 ~1.05 m  
2. **平射**：面向球门站位、轻量全身协同、12 档战术位置、30 段视频  
3. **评估**：穿门轨迹判定，进球率从终态 0% 提升到穿门 100%

整体在 **不破坏 Mock 主线、不重构 FSM** 的前提下，用最小 diff 显著提升了踢球动作真实感与演示可读性。

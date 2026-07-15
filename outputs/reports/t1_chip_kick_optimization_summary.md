# Booster T1 挑射（Chip）优化 — 会话总结

> 项目路径：`E:\tt1`  
> 主配置：`project3_kick_control/configs/t1_chip_kick.yaml`  
> 演示视频：`outputs/videos/chip_batch/t1_chip_kick_01~03.mp4`  
> 会话日期：2026-07-14

---

## 1. 任务背景

优化 Booster T1 机器人在 MuJoCo 仿真中的 **高踢 / 挑射（chip）** 动作，使其从「演示级摆腿」更接近真实踢球力学，同时保证球以明显抛物线 **空中过门**（低于 1.8 m 横梁）。

### 初始问题（根因分析）

| # | 问题 | 根因 |
|---|------|------|
| 1 | 动作机械、不像真人踢球 | `t1_kick_targets.py` 各 FSM 阶段仅少数关节 + smoothstep，躯干/手臂/支撑腿协同弱 |
| 2 | 弹道过高飞过横梁 | 触球冲量 `impulse_scale` / `post_contact_z_boost` 偏大 |
| 3 | 演示依赖 kinematic 控制 | `t1_kinematic_joints` + base anchor，重心转移非真实物理 |
| 4 | 球速主要来自脚本冲量 | `_maybe_boost_t1_ball_on_contact` 主导 loft，非脚面碰撞弧 |

### 硬性约束

- **不破坏** P0 Mock 主线（`default_kick.yaml`、`batch_test.yaml`、现有 pytest）
- **不重构** 平踢 FSM，仅增强 chip / T1 目标姿态与时序
- **最小 diff**，不接 ROS2 / 真机 / 新训 RL
- 视频保持分屏：`render_cameras: [behind, side_wide]`

---

## 2. 用户诉求演进（时间线）

```mermaid
flowchart LR
    A[动作真实感优化] --> B[球未踢先飞]
    B --> C[挑射弧度不明显]
    C --> D[踢球前球就动]
    D --> E[空中进门]
    E --> F[更高过门 + 换站位]
    F --> G[面向球门中心踢]
```

| 轮次 | 用户反馈 | 核心诉求 |
|------|----------|----------|
| 1 | 初始任务书 | 全身协同姿态 + 压弹道入门框 + 峰高 0.8–1.5 m |
| 2 | 第二个视频还没踢就飞出去 | 修复过早触球 / 错误阶段冲量 |
| 3 | 挑射幅度不明显 | 加大抛物线、压低水平冲量 |
| 4 | 踢球前球就动了 | 摆腿蹭球导致球位移 |
| 5 | 球能在空中进门 | 调整机器人/球站位与弹道 |
| 6 | 再高一点过门 + 换站位 | 过门 ~1.0 m，三档侧向站位轮换 |
| 7 | 面向球门中心踢 | 侧身站位时 yaw 对准球门中心 (7, 0) |

---

## 3. 我们做了什么

### 3.1 全身协同 chip 姿态（`t1_kick_targets.py`）

为 chip 模式各 FSM 阶段扩展全身关节目标，平踢路径不变：

| 阶段 | 协同内容 |
|------|----------|
| **SHIFT_WEIGHT** | 支撑腿髋/踝 roll、轻屈膝承重；踢球腿后收防蹭球；躯干侧倾；手臂反向摆 |
| **LIFT_LEG** | 踢球腿屈膝抬腿、脚尖下指；支撑腿稳定 |
| **BACK_SWING** | 大腿后摆、小腿深屈蓄力；手臂后摆加大 |
| **FORWARD_SWING / CONTACT** | 髋快速前摆、膝打开、踝 pitch 朝下挑球；躯干前倾 |
| **RETRACT** | 短随摆 + 支撑腿缓冲屈膝 |
| **RECOVER** | 渐回 home，避免瞬移 |

新增 YAML 可配参数：`support_hip_roll_deg`、`arm_swing_deg`、`lift_knee_extra_deg`、`back_swing_knee_extra_deg` 等。

### 3.2 时序与物理参数（`t1_chip_kick.yaml`）

- **时序**：后摆加长 (0.40s)、前摆加快 (0.26s)、触球极短 (0.08s)、收腿/恢复延长
- **弹道**：`target_loft_deg: 42`、`impulse_scale: 1.50`、`post_contact_z_boost: 1.38`
- **水平分量**：`horizontal_impulse_scale: 0.78`（压低平飞、抬高侧视弧度）
- **平衡**：`roll_kp/pitch_kp: 0.82`，`maximum_correction: 0.32`
- **站位**：`spawn_position: [4.30, 0, 0]`（前移靠近球门）
- **三档 preset**：y = +0.85 / -0.90 / +0.15 侧向轮换
- **面向球门**：`face_goal: true`，`ball_offset: [0.28, -0.08]`（机器人系前向/横向）

### 3.3 触球物理门控（`mujoco_env.py`）

| 机制 | 函数 | 作用 |
|------|------|------|
| 阶段门控 | `kick_phase_allows_t1_ball_boost()` | 仅 `FORWARD_SWING` / `CONTACT` 才施加 chip 冲量 |
| 脚部位门控 | `is_kick_foot_ball_collision()` | 必须是踢球脚（右脚 `right_foot_link`） |
| 触球前锁球 | `_maybe_anchor_t1_ball_before_kick()` | 正式触球前球位/速度归零，防摆腿蹭球 |
| 触球后收腿 | `_snap_t1_kick_leg_after_contact()` | 触球后立即收腿，防脚刮球压平弹道 |
| 基座 yaw | `_apply_t1_base_yaw()` | 根据 `direction_deg` 设置浮动基座朝向 |
| spawn 平移 | `_initialize_scene()` | 支持 `robot.spawn_position` 初始化站位 |

### 3.4 瞄准与站位（`kick_aim.py` + `batch_runner.py`）

- `direction_deg_from_xy()`：从 spawn 原点计算朝向球门中心的角度
- `ball_world_position_from_spawn()`：机器人系 `ball_offset` → 世界坐标（随 yaw 旋转）
- `configure_t1_spawn_facing_goal()`：统一计算 `direction_deg` + 球位
- `yaw_quaternion_wxyz()`：MuJoCo 基座四元数
- `batch_runner.apply_trial_perturbation()`：preset 只设 spawn/ball_offset，再调 `configure_t1_spawn_facing_goal`

### 3.5 测试与验收

- 新增/更新单测：`test_kick_aim.py`、`test_t1_ball_contact_gate.py`、`test_chip_kick.py`
- 视频批量渲染：`scripts/run_t1_chip_video_batch.py --count 3`
- 测试环境：需 `py -3.10`（默认 Anaconda 3.7 pytest 过旧会失败）

---

## 4. 技术难点与解决方案

### 难点 1：球「未踢先飞」（第二个视频）

**现象**：t ≈ 0.5 s、`SHIFT_WEIGHT` 阶段球就飞出。

**根因**：`_maybe_detect_ball_contact` 在 **任意 FSM 阶段** 检测到脚碰球即施加全额 chip 冲量；移重心时右脚轻蹭球即触发。

**解法**：
1. 冲量门控：仅 `FORWARD_SWING` / `CONTACT` + 踢球脚碰撞
2. `SHIFT_WEIGHT` 踢球腿后收，减少蹭球概率

**结果**：触球时刻稳定在 **~1.84–1.86 s**，`FORWARD_SWING` 阶段。

---

### 难点 2：挑射弧度不明显 / seed 间峰高差异大

**现象**：侧视像平推；seed 42 峰高仅 0.46 m，其他约 1.06 m。

**根因**：
1. 冲量在前摆阶段施加后，踢球腿仍沿 kinematic 轨迹前扫，**脚刮球**把球压在地上滑
2. 水平冲量相对垂直分量过大，抛物线偏平

**解法**：
1. `_snap_t1_kick_leg_after_contact()`：触球后立即收腿
2. 新增 `horizontal_impulse_scale: 0.78`
3. 提高 `target_loft_deg`、触球踝角、抬腿幅度

**结果**：三局峰高统一 **1.35 m**，vz **5.07 m/s**，侧视弧度明显。

---

### 难点 3：踢球前球就动了

**现象**：无冲量阶段，摆腿物理碰撞仍推动球。

**根因**：`SHIFT_WEIGHT` / `LIFT_LEG` 等阶段脚与球发生 MuJoCo 物理接触。

**解法**：
1. `_maybe_anchor_t1_ball_before_kick()`：每物理步将球钉在初始位姿
2. 仅在 `contact_happened == True`（正式触球检测）后释放
3. 单测 `test_t1_ball_stays_anchored_before_forward_swing` 验证

---

### 难点 4：球不过门 / 过门偏低

**现象**：距球门 ~6.8 m 时，球到达门线高度偏低（~0.5 m），像贴地滚入。

**根因**：spawn 太远，抛物线顶点在过门线之前已下降。

**解法**：
1. `spawn_position` 前移至 x ≈ 4.3 m
2. 微调冲量与 loft 使过门线高度 ~1.0 m

**结果**：过门高度 **1.04–1.06 m**（空中穿过门框）。

---

### 难点 5：侧身站位仍沿场地 x 轴踢

**现象**：侧向 preset（y = ±0.85）时，机器人身体朝 +x，踢球方向未对准球门中心。

**根因**：原先 `direction_deg` 固定 0°，球位用世界坐标偏移，未随站位旋转。

**解法**：
1. `face_goal: true` → 从 spawn 算朝向 (7, 0) 的 `direction_deg`
2. `_apply_t1_base_yaw()` 设置基座四元数
3. `ball_offset` 在机器人局部系定义，经 yaw 变换到世界坐标

**结果（seed 42–44）**：

| Seed | 站位 (x, y) | 朝向角度 | chip_success |
|------|-------------|----------|--------------|
| 42 | (4.30, +0.85) | -17.47° | ✓ |
| 43 | (4.30, -0.90) | +18.43° | ✓ |
| 44 | (4.25, +0.15) | -3.12° | ✓ |

---

## 5. 指标演进（优化前后对比）

| 指标 | 优化前 | 最终 |
|------|--------|------|
| 峰高 | 2.74 m（飞过横梁）→ 0.87 m（偏低）→ 0.46~1.06 m（不稳定） | **1.35 m**（三局一致） |
| 过门高度 | ~0.5 m（贴地） | **~1.04–1.06 m**（空中） |
| 触球时刻 | 0.5 s（SHIFT_WEIGHT，误触） | **~1.85 s**（FORWARD_SWING） |
| vz | 7.28 m/s | **5.07 m/s** |
| 机器人跌倒 | — | **否** |
| chip_success | — | **3/3 通过** |
| 面向球门 | 固定 0° | **随站位自动对准球门中心** |

---

## 6. 改动文件清单

| 文件 | 改动类型 |
|------|----------|
| `project3_kick_control/control/t1_kick_targets.py` | chip 全身协同姿态 |
| `project3_kick_control/configs/t1_chip_kick.yaml` | 时序、chip 参数、站位、face_goal |
| `project3_kick_control/environment/mujoco_env.py` | 触球门控、锁球、收腿、yaw、spawn |
| `project3_kick_control/control/kick_aim.py` | 瞄准、球位变换、configure_t1_spawn_facing_goal |
| `project3_kick_control/evaluation/batch_runner.py` | preset 轮换 + face_goal 集成 |
| `tests/unit/test_kick_aim.py` | 新增面向球门单测 |
| `tests/unit/test_t1_ball_contact_gate.py` | 触球门控 + 锁球单测 |
| `tests/unit/test_chip_kick.py` | chip 配置回归 |
| `scripts/run_t1_chip_video_batch.py` | 视频批量渲染（未改逻辑，用于验收） |

---

## 7. 架构示意（触球链路）

```
FSM 阶段推进
    │
    ├─ SHIFT_WEIGHT / LIFT_LEG / BACK_SWING
    │       └─ _maybe_anchor_t1_ball_before_kick()  ← 球钉住
    │       └─ 冲量门控：拒绝
    │
    ├─ FORWARD_SWING
    │       └─ 踢球脚碰球 → 冲量门控：允许
    │       └─ _maybe_boost_t1_ball_on_contact()
    │       └─ _snap_t1_kick_leg_after_contact()    ← 脚收回
    │       └─ contact_happened = True → 释放球锚定
    │
    └─ RETRACT / RECOVER → 渐回稳态
```

---

## 8. 可调参数速查

若需继续微调，优先改 `t1_chip_kick.yaml` 中：

| 参数 | 当前值 | 效果 |
|------|--------|------|
| `post_contact_z_boost` | 1.38 | ↑ 峰高 / 过门高度 |
| `horizontal_impulse_scale` | 0.78 | ↓ 更陡抛物线 |
| `target_loft_deg` | 42 | 出射仰角 |
| `contact_foot_pitch_deg` | -38 | 触球踝角（负=脚尖下指） |
| `spawn_position[0]` | 4.30 | ↑ 更近球门、过门更高 |
| `random_aim_in_goal` | false | true 时随机瞄准门内 y |

重渲命令：

```bash
py -3.10 scripts/run_t1_chip_video_batch.py --count 3 --output-dir outputs/videos/chip_batch
```

单测：

```bash
py -3.10 -m pytest tests/unit/test_kick_aim.py tests/unit/test_chip_kick.py tests/unit/test_t1_ball_contact_gate.py -q
```

---

## 9. 结论

本次会话围绕 Booster T1 chip 挑射，从 **动作真实感** 出发，逐轮修复了 **过早触球、脚刮球、蹭球位移、弹道过平、站位过远、侧身不瞄准** 等连锁问题。核心思路是：

1. **姿态驱动**：用全身 FSM 目标表达真实挑射力学，而非单纯加大冲量
2. **阶段门控**：冲量只在合法踢球阶段、合法脚部位生效
3. **球状态管理**：触球前锚定、触球后收腿释放，解耦 kinematic 摆腿与物理球运动
4. **场景配置**：站位前移 + 面向球门 + 三档 preset，实现侧身站位空中过门

最终三局视频均满足：峰高 1.35 m、空中过门 ~1.05 m、chip_success 通过、机器人未跌倒，侧身时身体与踢球方向均指向球门中心。

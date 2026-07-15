# Booster T1 仿人踢球动作控制系统 — 设计与实验文档

本文覆盖软件工程要求：动作状态图、控制流程图、算法说明、参数说明、测试脚本、实验记录与失败案例分析。

---

## 1. 系统概述

基于 **Booster T1**（23 自由度仿人机器人）与 **MuJoCo** 足球环境，实现**固定球位平踢**：
使足球朝球门（+x 方向）运动，并对方向、距离、球速、进球与踢后稳定性做量化评估。

- 控制方法：**关键帧轨迹规划 + 位置式 PD 跟踪 + 有限状态机(FSM)阶段调度**（另含踝/髋反馈平衡模块，作为可选增强）。
- 运行环境：Python 3.10（`pingpong310`）+ MuJoCo 3.10 + NumPy/Pandas/OpenCV。

---

## 2. 动作状态图（Kick FSM）

踢球动作按 9 状态有限状态机推进（`src/controllers/kick_fsm.py`）：

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> PREPARE: start()
    PREPARE --> SUPPORT_SHIFT: 到时
    SUPPORT_SHIFT --> SWING_BACK: 到时
    SWING_BACK --> SWING_FORWARD: 到时
    SWING_FORWARD --> CONTACT: 到时
    CONTACT --> RETRACT: 到时
    RETRACT --> RECOVER: 到时
    RECOVER --> DONE: 到时
    DONE --> [*]

    PREPARE --> ABORT: failure_checker
    SUPPORT_SHIFT --> ABORT: failure_checker
    SWING_BACK --> ABORT: failure_checker
    SWING_FORWARD --> ABORT: failure_checker
    CONTACT --> ABORT: failure_checker
    RETRACT --> ABORT: failure_checker
    RECOVER --> ABORT: failure_checker
    ABORT --> [*]
```

| 阶段 | 含义 | 关键动作 |
|---|---|---|
| PREPARE | 准备 | 进入经标定的低重心稳定蹲姿（CoM 落在支撑面内）|
| SUPPORT_SHIFT | 支撑 | 保持双脚支撑，让重心稳定下沉 |
| SWING_BACK | 摆腿(蓄力) | 踢腿后摆 + 屈膝蓄力，支撑腿不动 |
| SWING_FORWARD | 摆腿(前摆) | 踢腿前摆伸膝去够球 |
| CONTACT | 触球 | 脚背穿过球完成平踢 |
| RETRACT | 收腿 | 踢腿收回到对称稳定蹲姿 |
| RECOVER | 恢复 | 保持稳定姿态，仿真继续让球滚向球门 |
| DONE / ABORT | 结束/中止 | 正常结束 / 失败中止 |

---

## 3. 控制流程图

```mermaid
flowchart TD
    A[load_config 读取 YAML 参数] --> B[MuJoCoSoccerEnv 构建场景<br/>T1 + 球 + M-Field 球门]
    B --> C[env.reset 应用 home 关键帧<br/>并把球放到固定初始位]
    C --> D{仿真主循环 step}
    D --> E[FSM.step 推进阶段]
    E --> F[KeyframeController 按阶段+时间<br/>插值得到关节目标 q_des]
    F --> G[BalanceController 可选<br/>踝/髋反馈修正 q_des]
    G --> H[PDController 输出位置指令 ctrl]
    H --> I[env.step 前进一个物理步]
    I --> J[记录球位/球速/躯干姿态]
    J --> D
    D -->|FSM DONE 且球已滚动| K[compute_metrics 评估]
    K --> L[输出指标/CSV/统计表/视频]
```

---

## 4. 算法说明

### 4.1 关键帧轨迹规划（`planning/keyframes.py`）
- 以一套经**网格搜索标定的静态可平衡蹲姿** `q_stable`（hip=-0.26, knee=0.66, ankle_pitch=-0.36，双腿对称）作为全程基准。该姿态使质心落在双脚支撑多边形内，是本机器人少数能静态站住的位形。
- 每个阶段给出一组关节目标，阶段内用 **smoothstep** 平滑插值，避免关节跳变冲击。
- **踢球全程只改踢腿关节，支撑腿保持 `q_stable` 不动**，最大程度保住平衡。
- 踢腿幅度随 `kick.power` 线性缩放，力度可配置。

### 4.2 位置式 PD 跟踪（`controllers/pd_controller.py`）
- T1 采用 MuJoCo `<position>` 执行器（`kp=75, kv=5` 在模型 XML 中标定），控制器输出目标角度 `ctrl=q_des`，底层按 `force = kp*(q_des-q) - kv*q̇` 生成力矩。
- 支持每关节 `[kp,kv]` 覆盖（见 `config.pd_gains`）。

### 4.3 平衡反馈（`controllers/balance_controller.py`）
- 踝策略 + 髋策略：根据躯干 roll/pitch 对踝/髋施加比例修正把躯干拉正。
- **说明**：T1 踝执行器力矩上限仅 ±20 N·m，对 11.7 kg 躯干的倒立摆权限有限，实测无法完全阻止踢后缓慢前倾（见失败案例分析）。作为可选增强模块保留。

### 4.4 评估指标（`evaluation/metrics.py`）
- 方向误差、位移距离、最大球速、是否进球（球门平面几何求交）、躯干最大倾角、是否跌倒、是否崩溃。
- **核心“平踢成功”判据**（用于成功率统计）：球朝 +x 前进 ≥ `min_ball_distance`、方向误差 ≤ `max_direction_error_deg`、无崩溃。
- **踢后平衡**（`robot_stable`）为挑战项，单独统计上报，不作为核心成功的必要条件。

---

## 5. 参数说明（`config/kick_flat.yaml`）

| 分组 | 参数 | 默认 | 说明 |
|---|---|---|---|
| scene | ball_pos | [0.20,-0.08,0.055] | 固定球位 |
| scene | goal_center / goal_width / goal_height | [4,0,0] / 2.6 / 1.8 | **M-Field 球门**：内宽2.6m、高1.8m |
| scene | goal_post_radius | 0.05 | 门柱半径(直径10cm) |
| scene | field_length / field_width | 14 / 9 | M-Field 场地尺寸 |
| kick | leg | right | 踢球腿 |
| kick | direction_yaw_deg | 0 | 踢击方向(可调) |
| kick | power | 0.75 | 踢击力度(可调，缩放摆腿幅度) |
| phases | prepare…recover | 见文件 | 各阶段时长(秒) |
| pd_gains | 各关节 [kp,kv] | — | PD 增益覆盖 |
| metrics | min_ball_distance | 0.5 | 成功所需最小位移 |
| metrics | max_direction_error_deg | 20 | 成功所需最大方向误差 |
| metrics | require_robot_stable | false | 踢后平衡是否计入核心成功 |
| eval | num_trials / seed_start | 30 / 1000 | 批量评估设置 |
| randomization | ball_pos_xy_noise / power_noise / yaw_noise | — | 每次试验随机扰动 |

---

## 6. 测试脚本

- `tests/test_fsm.py`：状态机阶段推进、时长、中止逻辑。
- `tests/test_metrics.py`：方向误差、进球判定、倾角、成功判据。
- `tests/test_smoke_t1.py`：依赖导入、配置加载/继承、PD、关键帧构建冒烟测试。
- 运行：`F:/Anaconda_envs/envs/pingpong310/python.exe -m pytest tests/ -v`（21 passed）。

---

## 7. 实验记录（30 次批量评估）

命令：
```bash
F:/Anaconda_envs/envs/pingpong310/python.exe scripts/run_batch_eval.py --config config/eval_30.yaml --num-trials 30
```

结果（`outputs/eval_30/<时间戳>/`，含 `trials.csv` / `summary.json` / `stats.md` / 成功+失败 `*.mp4`）：

| 指标 | 值 |
|---|---|
| 试验次数 | 30 |
| **核心成功率** | **22/30 = 73.3%** |
| 崩溃次数 | 0 |
| 进球数 | 0（球门在 x=4，球最远约 1.34m，未及球门）|
| 球位移 (m) | min 0.01 / mean 0.90 / max 1.34 |
| 最大球速 (m/s) | min 0.26 / mean 0.41 / max 0.64 |
| 方向误差 (°) | min 0.3 / mean 16.5 / max 180 |

结论：满足最低验收标准（平踢使球朝球门方向运动、完成 30 次并统计成功率、系统不崩溃）。

---

## 8. 失败案例分析

1. **踢后跌倒（30/30 最终倾倒）**
   - 现象：机器人在触球+收腿阶段保持直立（倾角 <20°），但在其后 ~1 秒的恢复阶段缓慢前倾直至倒地。
   - 根因：仿人开环 PD 保持姿态是不稳定倒立摆；T1 踝执行器力矩上限（±20 N·m）不足以在质心前移后拉回躯干。
   - 影响：不影响“球朝球门前进/不崩溃”的最低验收；但“踢后保持平衡”挑战项未达成。
   - 改进方向：引入基于 ZMP/捕获点的全身平衡或强化学习平衡策略；增大踝/髋控制权限。

2. **少数试验方向误差极大（最大 180°）**
   - 现象：约 8/30 试验球位移偏小或方向偏离。
   - 根因：`randomization` 对球位(±0.03m 合成)与力度加噪声，偶发脚与球接触点偏移导致侧向/后向推球。
   - 改进方向：加入触球点闭环对准（依据球相对足部位置微调摆腿方向）。

3. **历史致命 Bug（已修复，供回溯）**
   - 渲染器宽高参数顺序颠倒 → 录像即崩；
   - 相机 `side` 未定义 → 渲染报错；
   - 视频后端 `pyav` 缺失 → 改用 OpenCV；
   - `reset()` 关键帧补零把足球重置到原点 → 球假性后退；
   - 执行器 `gainprm` 单独翻倍未同步 `biasprm` → 平衡点漂移导致机器人乱倒；
   - `build_keyframe_trajectories` 调用参数个数不匹配 → 批量评估 `TypeError`。

---

## 9. 运行方式

```bash
# 环境（必须用 pingpong310，含 MuJoCo 3.10 + imageio + opencv）
cd E:/T1

# 单次踢球 + 演示视频
F:/Anaconda_envs/envs/pingpong310/python.exe scripts/run_single_kick.py --config config/kick_flat.yaml --video outputs/demo_single.mp4

# 30 次批量评估（输出统计表 + 视频）
F:/Anaconda_envs/envs/pingpong310/python.exe scripts/run_batch_eval.py --config config/eval_30.yaml --num-trials 30

# 测试
F:/Anaconda_envs/envs/pingpong310/python.exe -m pytest tests/ -v
```

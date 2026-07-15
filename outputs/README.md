# 运行结果、日志与视频归档索引

**归档位置**：本交付包 `outputs/`（已含 **83 段 MP4**、**7 张 PNG**、JSON/CSV/LOG）  
**原始开发路径**：可从 `tt1` 用 `scripts/sync_from_tt1.ps1` 重新同步

---

## 1. 目录结构

```text
outputs/
├── logs/                          # 运行日志
├── reports/                       # JSON/Markdown 评估报告
├── figures/                       # 统计图（批量实验后生成）
├── videos/                        # 视频元数据与路径索引
│   ├── chip_batch/                # Chip 挑射 3 段
│   └── field_batch/               # M-Field 球场 30 段
├── t1_v1_first_attempt/           # E:/T1 第一次尝试失败数据镜像
│   ├── eval_30/20260708_043046/   # 规则基线 30 trial
│   └── rl_metrics/                # PPO v2~v12 指标
├── t1_stability/                  # 稳定性调参变体
├── goal_tuning/                   # 进球力度调参
├── rl_hard/                       # 残差 PPO 困难 Mock 评估
├── t1_stable_batch_summary.json   # T1 stable 30 trial 汇总
└── t1_stable_batch.csv            # T1 stable 逐 seed 明细
```

---

## 2. 日志文件（logs/）

| 文件 | 内容 | 关键结果 |
|------|------|----------|
| [`logs/pytest_full.log`](logs/pytest_full.log) | 全量 pytest 输出 | **107 passed in 35.00s** |
| [`logs/t1_stable_batch_run.log`](logs/t1_stable_batch_run.log) | T1 stable 30 seed 批量 | seed 42–71 全部 `fell=False` |
| [`logs/mock_batch_30_full.log`](logs/mock_batch_30_full.log) | Mock 30 trial 批量 | Completed |
| [`logs/mujoco_kick_30_full.log`](logs/mujoco_kick_30_full.log) | MuJoCo 占位 30 trial | Completed |
| [`logs/t1_stability_compare_run.log`](logs/t1_stability_compare_run.log) | 稳定性变体对比 | s075~s095 对比 |
| [`logs/rl_hard_train_s090.log`](logs/rl_hard_train_s090.log) | 残差 PPO 训练日志 | Mock RL |
| [`logs/trials.csv`](logs/trials.csv) | 逐 trial CSV | MuJoCo 模型缺失 3 行 |

### pytest 日志摘要

```
109 passed in 36.19s   # 2026-07-09 验收
107 passed in 35.00s   # 最新归档
```

---

## 3. 评估报告（reports/）

| 文件 | 实验 | 关键指标 |
|------|------|----------|
| [`reports/t1_kick_stable_evaluation.json`](reports/t1_kick_stable_evaluation.json) | T1 stable 单次 demo | 穿门 4.10m，方向误差 1.21°，未跌倒 |
| [`reports/t1_kick_demo_evaluation.json`](reports/t1_kick_demo_evaluation.json) | T1 demo 评估 | 含完整 state_history |
| [`reports/t1_kick_field_evaluation.json`](reports/t1_kick_field_evaluation.json) | M-Field 球场单次 | field 环境 |
| [`reports/summary_mock_batch_30.json`](reports/summary_mock_batch_30.json) | Mock 30 trial | overall 93.3%，goal **10%**，mock_robot_fell×2 |
| [`reports/summary_mujoco_kick_30.json`](reports/summary_mujoco_kick_30.json) | MuJoCo 占位 30 trial | overall **96.7%**，stability 100% |
| [`reports/summary_mujoco_default_3.json`](reports/summary_mujoco_default_3.json) | 模型缺失 3 trial | 全部 graceful fail |
| [`reports/summary.json`](reports/summary.json) | 通用汇总 | — |
| [`reports/summary.md`](reports/summary.md) | 可读汇总 | failure_reason 统计 |

---

## 4. T1 Stable 批量结果

| 文件 | 内容 |
|------|------|
| [`t1_stable_batch_summary.json`](t1_stable_batch_summary.json) | 30 trial 汇总 |
| [`t1_stable_batch.csv`](t1_stable_batch.csv) | 逐 seed 明细 |

**汇总指标**（2026-07-09）：

| 指标 | 值 |
|------|-----|
| stability/contact/direction/goal 成功率 | **100%** |
| robot_fell_count | **0 / 30** |
| mean_ball_distance | **3.887 m** |
| mean_direction_error | **1.25°** |
| mean_maximum_ball_speed | **2.904 m/s** |
| batch_passed | **true** |

---

## 5. 视频归档（videos/）

### 5.1 元数据 JSON（已归档）

| 文件 | 内容 |
|------|------|
| [`videos/field_batch/field_batch_summary.json`](videos/field_batch/field_batch_summary.json) | 30 段 field 视频指标 |
| [`videos/chip_batch/chip_batch_summary.json`](videos/chip_batch/chip_batch_summary.json) | 3 段 chip 视频（修复后） |
| [`videos/chip_batch/chip_batch_summary_before_a3.json`](videos/chip_batch/chip_batch_summary_before_a3.json) | chip 调参前（失败对照） |

### 5.2 Field 批量（30/30 穿门）

| 指标 | 值 |
|------|-----|
| goal_rate | **100%** (30/30) |
| fall_count | **0** |
| maximum_ball_speed | ~3.38 m/s |

视频路径模式：`E:\tt1\outputs\videos\field_batch\t1_kick_field_01~30.mp4`

### 5.3 Chip 批量（3/3 成功）

| seed | cross_z (m) | peak_height (m) | max_speed (m/s) |
|:----:|:-----------:|:---------------:|:---------------:|
| 42 | 1.569 | 1.775 | 6.648 |
| 43 | 1.556 | 1.775 | 6.648 |
| 44 | 1.618 | 1.762 | 6.648 |

视频路径：`E:\tt1\outputs\videos\chip_batch\t1_chip_kick_01~03.mp4`

### 5.4 单次演示视频（重生成命令）

| 视频 | 生成命令 |
|------|----------|
| Mock demo | `bash scripts/run_mock_demo.sh` |
| T1 3D demo | `bash scripts/run_t1_mujoco_demo.sh` |
| T1 field | `bash scripts/run_t1_field_demo.sh` |

---

## 6. E:/T1 第一次尝试失败数据（t1_v1_first_attempt/）

> 来源：`E:/T1/outputs/eval_30/20260708_043046/`，镜像至本交付包供对照。

| 文件 | 内容 |
|------|------|
| [`t1_v1_first_attempt/eval_30/20260708_043046/summary.json`](t1_v1_first_attempt/eval_30/20260708_043046/summary.json) | 规则基线 30 trial 汇总 |
| [`t1_v1_first_attempt/eval_30/20260708_043046/stats.md`](t1_v1_first_attempt/eval_30/20260708_043046/stats.md) | 可读统计表 |
| [`t1_v1_first_attempt/eval_30/20260708_043046/trials.csv`](t1_v1_first_attempt/eval_30/20260708_043046/trials.csv) | 逐 trial 失败原因 |

**E:/T1 规则基线关键指标**：

| 指标 | 值 |
|------|-----|
| 核心成功率 | 22/30 = **73.3%** |
| 进球 | **0/30** |
| robot_fell | **30/30** |
| 平均球距 | 0.90 m（max 1.34 m，门线 x=4 m） |
| 方向误差 | mean 16.5°，max **180°** |

### PPO RL 演进（rl_metrics/）

| 版本 | success_rate | robot_fell | direction_error 均值 |
|:----:|:-----------:|:----------:|:-------------------:|
| v2 | **0%** | **30/30** | 28.7° |
| v3 | 6.7% | 0/30 | — |
| v6a | 23.3% | 8/30 | — |
| **v8（最高）** | **46.7%** | 0/30 | **66.5°** |
| v12 | 26.7% | 2/30 | — |

JSON 文件：`t1_v1_first_attempt/rl_metrics/rl_kick_balanced_v{2,3,6,6a,7..12}.json`

---

## 7. 调参与 RL 对照

| 文件 | 实验 | 关键结果 |
|------|------|----------|
| [`goal_tuning/residual_kick_hard/reports/summary.md`](goal_tuning/residual_kick_hard/reports/summary.md) | 调参前 Mock | goal_success **43.3%**（17 次 short_of_goal_line） |
| [`goal_tuning/residual_kick_hard/logs/trials.csv`](goal_tuning/residual_kick_hard/logs/trials.csv) | 调参前逐 trial | — |
| [`goal_tuning_comparison.json`](goal_tuning_comparison.json) | 力度 sweep | strength 0.90 → goal 96.7% |
| [`t1_stability_comparison.json`](t1_stability_comparison.json) | stable 变体 | lower_strength goal 失败 |
| [`rl_hard/evaluation_report_baseline.json`](rl_hard/evaluation_report_baseline.json) | 规则基线 Mock RL | goal_success **33.3%** |
| [`rl_hard/evaluation_report_residual.json`](rl_hard/evaluation_report_residual.json) | 残差 PPO | goal_success **23.3%**（更差） |
| [`rl_hard/training_rewards.json`](rl_hard/training_rewards.json) | 训练曲线数据 | — |

---

## 8. 统计图（figures/）

批量实验后自动生成 7 张 PNG，路径引用见各 `summary*.json` 中 `output_files` 字段：

- `contact_success_rate.png`
- `direction_success_rate.png`
- `goal_success_rate.png`
- `direction_error.png`
- `ball_speed.png`
- `ball_distance.png`
- `recovery_time.png`

重生成：`bash scripts/run_batch_evaluation.sh`

---

## 9. 快速重跑与补全媒体

【Ubuntu WSL】

```bash
cd /mnt/e/tt1
source .venv/bin/activate

# 补全统计图 + CSV
bash scripts/run_batch_evaluation.sh

# 补全 T1 演示视频
export MUJOCO_GL=egl
bash scripts/run_t1_mujoco_demo.sh

# 补全 field/chip 视频（若脚本存在）
bash scripts/run_t1_field_demo.sh
```

生成后复制至本交付包 `outputs/` 对应子目录即可。

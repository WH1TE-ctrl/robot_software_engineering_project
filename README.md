# Booster T1 仿人踢球动作控制系统 — 课程交付包

**本文件夹为完整自包含交付包**，可直接从 `tt1` 拆出独立提交，无需上级目录。

---

## 包内内容

| 内容 | 路径 |
|------|------|
| 可运行源代码 | `common/`、`project3_kick_control/`、`tests/`、`scripts/` |
| 虚拟环境 | `.venv/`（Windows，已安装 requirements + dev） |
| 设计文档 | `docs/`（01–09 + 失败案例） |
| 运行结果/日志 | `outputs/logs/`、`outputs/reports/` |
| 演示视频 **83 段** | `outputs/videos/` |
| 统计图 7 张 | `outputs/figures/` |
| 答辩 PPT / 报告 | `演示材料/` |
| 交付清单 | [`交付清单.md`](交付清单.md) |

---

## 快速开始

### Windows

```powershell
cd robot_software_engineering_project
.\.venv\Scripts\Activate.ps1
python -m pytest tests/unit -q
python -m project3_kick_control.main --env mock --config project3_kick_control/configs/default_kick.yaml
```

若需重建虚拟环境：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup_env.ps1
```

### Ubuntu WSL（推荐 MuJoCo/T1 演示）

```bash
cd robot_software_engineering_project
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
bash scripts/setup_wsl.sh
bash scripts/run_t1_mujoco_demo.sh
```

---

## 目录结构

```text
robot_software_engineering_project/
├── .venv/                      # Windows 虚拟环境
├── common/                     # 公共接口与工具
├── project3_kick_control/      # 核心实现（踢球控制）
├── project1_dance/ … project6_vision_state/  # 课程模块占位/说明
├── tests/                      # 109+ pytest 用例
├── scripts/                    # 运行与同步脚本
├── docs/                       # 9 项交付文档
├── outputs/                    # 运行结果、日志、视频、统计图
├── 演示材料/                    # 答辩 PPT、Word 报告
├── assets/                     # T1 资源（若已 setup）
├── requirements*.txt
├── pyproject.toml
├── 交付清单.md
└── README.md
```

---

## 核心成果

| 指标 | 结果 |
|------|------|
| pytest | 107~109 passed |
| T1 stable 30 trials | 四项成功率 100%，跌倒 0/30 |
| Field 30 段视频 | 穿门 30/30 |
| Chip 3 段 | chip_success 3/3 |
| 演示视频 | 83 段 MP4（~57 MB） |

详见 [`docs/09_性能指标与问题修复记录.md`](docs/09_性能指标与问题修复记录.md)

---

## 从 tt1 重新同步

若上级 `tt1` 有更新，在本包内执行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/sync_from_tt1.ps1
```

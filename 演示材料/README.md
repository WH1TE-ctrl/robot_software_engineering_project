# 演示材料

**本目录已包含答辩 PPT 与 Word 报告**；演示视频在 [`../outputs/videos/`](../outputs/videos/)（**83 段 MP4**）。

---

## 1. 本目录文件

| 文件 | 说明 |
|------|------|
| `Booster_T1_答辩_PPT*.pptx` | 答辩幻灯片（含内嵌视频版本） |
| `Booster_T1_踢球控制系统_完整项目报告.docx` | Word 完整报告（若已生成） |

---

## 2. 演示视频（outputs/videos/）

| 视频 | 说明 |
|------|------|
| `mock_demo.mp4` | Mock 规则控制演示 |
| `t1_kick_demo.mp4` | T1 3D 侧视踢球 |
| `t1_kick_stable.mp4` | stable 配置 |
| `t1_kick_field_demo.mp4` | M-Field 球场 |
| `chip-42~44.mp4` | chip 挑射 |
| `field_batch/t1_kick_field_01~30.mp4` | 球场批量 30 段 |
| `chip_batch/t1_chip_kick_01~03.mp4` | chip 批量 |

【Windows】打开视频目录：

```powershell
explorer.exe .\outputs\videos
```

---

## 3. 现场演示流程（5–8 分钟）

```powershell
cd robot_software_engineering_project
.\.venv\Scripts\Activate.ps1
python -m project3_kick_control.main --env mock --config project3_kick_control/configs/default_kick.yaml
python -m pytest tests/unit -q
explorer.exe .\outputs\videos\t1_kick_demo.mp4
```

WSL T1 3D 实时/离屏：

```bash
bash scripts/run_t1_mujoco_demo.sh
```

---

## 4. 统计图

[`../outputs/figures/`](../outputs/figures/) — 7 张批量实验统计 PNG

---

## 5. 性能与修复记录

[`../docs/09_性能指标与问题修复记录.md`](../docs/09_性能指标与问题修复记录.md)

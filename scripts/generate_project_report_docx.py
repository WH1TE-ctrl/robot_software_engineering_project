#!/usr/bin/env python3
"""Generate Booster T1 kick control project report as Word document with figures."""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
T1_V1_SNAPSHOT = ROOT / "outputs" / "t1_v1_first_attempt"  # E:/T1 数据本地快照（报告专用）
FIG_DIR = ROOT / "outputs" / "report_figures"
FONT_DIR = ROOT / "assets" / "fonts"
DOCX_FULL = ROOT / "docs" / "Booster_T1_踢球控制系统_完整项目报告.docx"
DOCX_OUT_ALT = ROOT / "docs" / "Booster_T1_踢球控制系统_项目报告_v2.docx"
DOCX_OUT_ALT2 = ROOT / "docs" / "Booster_T1_踢球控制系统_项目报告_v3.docx"
DOCX_OUT_ALT3 = ROOT / "docs" / "Booster_T1_踢球控制系统_项目报告_v4.docx"
DOCX_OUT_ALT4 = ROOT / "docs" / "Booster_T1_踢球控制系统_项目报告_v5.docx"
NOTO_URL = (
    "https://github.com/googlefonts/noto-cjk/raw/main/Sans/OTF/SimplifiedChinese/"
    "NotoSansSC-Regular.otf"
)


def ensure_cjk_font() -> str:
    """Use Windows CJK font via WSL mount, or download Noto into project."""
    from matplotlib import font_manager

    win_fonts = [
        Path("/mnt/c/Windows/Fonts/msyh.ttc"),
        Path("/mnt/c/Windows/Fonts/simhei.ttf"),
        Path("/mnt/c/Windows/Fonts/simsun.ttc"),
    ]
    for fp in win_fonts:
        if fp.exists():
            font_manager.fontManager.addfont(str(fp))
            prop = font_manager.FontProperties(fname=str(fp))
            return prop.get_name()

    FONT_DIR.mkdir(parents=True, exist_ok=True)
    local_font = FONT_DIR / "NotoSansSC-Regular.otf"
    if not local_font.exists():
        try:
            import urllib.request

            urllib.request.urlretrieve(NOTO_URL, local_font)
        except OSError:
            pass
    if local_font.exists():
        font_manager.fontManager.addfont(str(local_font))
        return "Noto Sans SC"

    for name in ("WenQuanYi Micro Hei", "Noto Sans CJK SC", "SimHei", "Microsoft YaHei"):
        if any(name.lower() in f.name.lower() for f in font_manager.fontManager.ttflist):
            return name
    return "DejaVu Sans"


def setup_matplotlib() -> None:
    font = ensure_cjk_font()
    plt.rcParams["font.sans-serif"] = [font, "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 150
    plt.rcParams["savefig.dpi"] = 150
    plt.rcParams["savefig.bbox"] = "tight"


def save_fig(name: str) -> Path:
    path = FIG_DIR / f"{name}.png"
    plt.savefig(path, facecolor="white", edgecolor="none")
    plt.close()
    return path


def draw_box(ax, x, y, w, h, text, fc="#E8F4FD", ec="#1565C0", fontsize=9):
    box = FancyBboxPatch(
        (x - w / 2, y - h / 2),
        w,
        h,
        boxstyle="round,pad=0.02,rounding_size=0.08",
        linewidth=1.5,
        edgecolor=ec,
        facecolor=fc,
    )
    ax.add_patch(box)
    ax.text(x, y, text, ha="center", va="center", fontsize=fontsize, wrap=True)


def arrow(ax, x1, y1, x2, y2):
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops=dict(arrowstyle="->", color="#424242", lw=1.4),
    )


def fig_system_architecture() -> Path:
    fig, ax = plt.subplots(figsize=(12, 4.5))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 4)
    ax.axis("off")
    ax.set_title("图1  系统总体架构", fontsize=14, fontweight="bold", pad=12)
    boxes = [
        (1.2, 2, "TaskCommand\n任务命令"),
        (3.2, 2, "KickStateMachine\n踢球状态机"),
        (5.2, 2, "KickController\n关键帧+轨迹+PD+平衡"),
        (7.2, 2, "RobotAction\n机器人动作"),
        (9.2, 2, "Mock / MuJoCo\n仿真环境"),
        (11.0, 2, "Evaluator\n评估输出"),
    ]
    for x, y, t in boxes:
        draw_box(ax, x, y, 1.6, 1.1, t)
    for i in range(len(boxes) - 1):
        arrow(ax, boxes[i][0] + 0.85, boxes[i][1], boxes[i + 1][0] - 0.85, boxes[i + 1][1])
    draw_box(ax, 9.2, 0.6, 2.2, 0.8, "WorldState\n世界状态反馈", fc="#FFF3E0", ec="#EF6C00")
    arrow(ax, 9.2, 1.35, 5.2, 1.35)
    ax.annotate("", xy=(5.2, 1.35), xytext=(9.2, 0.95), arrowprops=dict(arrowstyle="->", color="#EF6C00", lw=1.2, connectionstyle="arc3,rad=-0.3"))
    draw_box(ax, 11.0, 0.6, 2.0, 0.8, "CSV/JSON/视频", fc="#E8F5E9", ec="#2E7D32")
    arrow(ax, 11.0, 1.35, 11.0, 1.0)
    return save_fig("01_system_architecture")


def curved_arrow(
    ax,
    x1,
    y1,
    x2,
    y2,
    rad=0.3,
    color="#424242",
    lw=1.4,
    label=None,
    label_offset=(0, 0),
    fontsize=8,
):
    """Draw a smooth curved arrow between two points."""
    patch = FancyArrowPatch(
        (x1, y1),
        (x2, y2),
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle="-|>",
        color=color,
        lw=lw,
        mutation_scale=12,
        shrinkA=4,
        shrinkB=4,
    )
    ax.add_patch(patch)
    if label:
        mx, my = (x1 + x2) / 2 + label_offset[0], (y1 + y2) / 2 + label_offset[1]
        ax.text(mx, my, label, ha="center", va="center", fontsize=fontsize, color=color)


def draw_diamond(ax, x, y, w, h, text, fc="#FFF9C4", ec="#F9A825", fontsize=8):
    pts = np.array([[x, y + h / 2], [x + w / 2, y], [x, y - h / 2], [x - w / 2, y], [x, y + h / 2]])
    ax.plot(pts[:, 0], pts[:, 1], color=ec, lw=1.5)
    ax.fill(pts[:-1, 0], pts[:-1, 1], fc=fc, ec=ec, lw=1.5)
    ax.text(x, y, text, ha="center", va="center", fontsize=fontsize, wrap=True)


def fig_control_flow() -> Path:
    """Enhanced control flow with evaluation, visualization, failure logging and batch loop."""
    fig, ax = plt.subplots(figsize=(14, 16))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 20)
    ax.axis("off")
    ax.set_title("图2  控制流程图（含评估、可视化、失误记录与批量实验）", fontsize=14, fontweight="bold", pad=14)

    cx = 7.0  # main column center
    bw, bh = 4.8, 0.72

    main_steps = [
        (19.2, "开始"),
        (18.3, "加载 YAML 配置\n(direction/strength/关键帧/阈值)"),
        (17.4, "创建 Mock / MuJoCo 环境"),
        (16.5, "重置环境 · 固定球位 · 设置 seed"),
        (15.6, "创建 KICK 任务命令"),
        (14.7, "启动 KickStateMachine"),
        (13.8, "读取 WorldState\n(关节/球/躯干/接触)"),  # loop target
        (12.9, "FSM 决定当前阶段\n(PREPARE→…→STABLE)"),
        (12.0, "生成 RobotAction\n关键帧 + 轨迹 + PD + 平衡"),
        (11.1, "环境 step 仿真\n(MuJoCo 触球门控)"),
        (10.2, "安全检查\n(跌倒 / 超时 / NaN / 限幅)"),
    ]
    for y, text in main_steps:
        draw_box(ax, cx, y, bw, 0.82 if "\n" in text else bh, text, fc="#E3F2FD", ec="#1565C0", fontsize=8.5)
    for i in range(len(main_steps) - 1):
        arrow(ax, cx, main_steps[i][0] - 0.42, cx, main_steps[i + 1][0] + 0.42)

    # --- Decision: safety pass? ---
    dy_safe = 9.2
    draw_diamond(ax, cx, dy_safe, 2.6, 1.0, "安全\n通过?", fontsize=8)

    # Safety fail branch (right)
    sx, sy = 10.8, 9.2
    draw_box(ax, sx, sy, 3.6, 0.95, "记录失误案例\nfailure_stage / failure_reason\n→ EvaluationLog", fc="#FFEBEE", ec="#C62828", fontsize=8)
    curved_arrow(ax, cx + 1.35, dy_safe, sx - 1.85, sy, rad=-0.15, color="#C62828", label="否", label_offset=(0.2, 0.35), fontsize=8)
    draw_box(ax, sx, 7.8, 3.4, 0.72, "标记 FAILED / 跌倒\nstability_success=false", fc="#FFEBEE", ec="#C62828", fontsize=8)
    arrow(ax, sx, sy - 0.55, sx, 8.15)

    # --- Decision: task complete? ---
    dy_done = 8.0
    draw_diamond(ax, cx, dy_done, 2.6, 1.0, "FSM\n终止?", fontsize=8)
    arrow(ax, cx, dy_safe - 0.55, cx, dy_done + 0.55)

    # Loop back (left arc) — smooth multi-segment curve
    loop_x, loop_y_top = 13.8, 13.8
    loop_pts_x = [cx - 2.4, 1.8, 1.8, cx - 2.4]
    loop_pts_y = [8.0, 8.0, 13.8, 13.8]
    for i in range(len(loop_pts_x) - 1):
        rad = 0.55 if i in (0, 2) else 0.0
        if i == 1:
            patch = FancyArrowPatch(
                (loop_pts_x[0], loop_pts_y[0]),
                (loop_pts_x[1], loop_pts_y[1]),
                connectionstyle="arc3,rad=0.0",
                arrowstyle="-",
                color="#C62828",
                lw=1.6,
            )
            ax.add_patch(patch)
            patch2 = FancyArrowPatch(
                (loop_pts_x[1], loop_pts_y[1]),
                (loop_pts_x[2], loop_pts_y[2]),
                connectionstyle="arc3,rad=0.0",
                arrowstyle="-",
                color="#C62828",
                lw=1.6,
            )
            ax.add_patch(patch2)
            curved_arrow(ax, loop_pts_x[2], loop_pts_y[2], loop_x - bw / 2 - 0.1, loop_y_top, rad=0.45, color="#C62828", lw=1.6)
        else:
            if i == 0:
                curved_arrow(ax, cx - 1.35, dy_done, loop_pts_x[0], loop_pts_y[0], rad=-0.35, color="#C62828", lw=1.6)
    ax.text(1.0, 10.8, "否\n继续控制循环", ha="center", va="center", fontsize=8.5, color="#C62828", rotation=90)

    # Yes branch -> evaluation pipeline
    eval_y = 6.8
    draw_box(ax, cx, eval_y, bw, 0.82, "Evaluator 计算指标\n方向/距离/球速/进球/稳定性/chip", fc="#E8F5E9", ec="#2E7D32", fontsize=8.5)
    arrow(ax, cx, dy_done - 0.55, cx, eval_y + 0.45)
    curved_arrow(ax, sx, 7.45, cx + 2.5, eval_y, rad=0.25, color="#C62828", lw=1.2, label="仍写入日志", label_offset=(0, 0.3), fontsize=7)

    # Output row: experiment records + visualization
    out_y = 5.6
    outputs = [
        (2.5, "CSV 实验记录\ntrials.csv\n(seed/指标/失误)"),
        (5.5, "JSON / Markdown\nsummary.json/.md"),
        (8.5, "统计图可视化\n成功率/球速/误差\noutputs/figures/"),
        (11.5, "演示视频 MP4\n叠加 FSM/球速/成败\noutputs/videos/"),
    ]
    for ox, ot in outputs:
        draw_box(ax, ox, out_y, 2.6, 1.05, ot, fc="#F3E5F5", ec="#6A1B9A", fontsize=7.5)
        curved_arrow(ax, cx, eval_y - 0.45, ox, out_y + 0.55, rad=0.12 if ox < cx else -0.12, color="#6A1B9A", lw=1.1)

    # Failure analysis summary
    fail_y = 4.2
    draw_box(ax, cx, fail_y, 6.2, 0.82, "失误案例汇总 · failure_breakdown 统计\n(触球未中/超时/模型缺失/RECOVER跌倒/误触球…)", fc="#FFF3E0", ec="#EF6C00", fontsize=8.5)
    arrow(ax, cx, out_y - 0.58, cx, fail_y + 0.45)
    for ox, _ in outputs:
        if ox <= 5.5:
            curved_arrow(ax, ox, out_y - 0.58, cx - 1.5, fail_y + 0.45, rad=0.08, color="#EF6C00", lw=0.9)

    # Batch decision
    dy_batch = 3.0
    draw_diamond(ax, cx, dy_batch, 2.8, 1.05, "批量还有\n下一 trial?", fontsize=8)
    arrow(ax, cx, fail_y - 0.45, cx, dy_batch + 0.55)

    # Batch yes -> reset (right arc)
    reset_y = 16.5
    curved_arrow(ax, cx + 1.45, dy_batch, 12.5, dy_batch, rad=-0.1, color="#1565C0", lw=1.4)
    curved_arrow(ax, 12.5, dy_batch, 12.5, reset_y, rad=0.0, color="#1565C0", lw=1.4)
    curved_arrow(ax, 12.5, reset_y, cx + bw / 2 + 0.15, reset_y, rad=0.2, color="#1565C0", lw=1.4)
    ax.text(12.8, 9.5, "是 · 下一 seed\n单次失败不中断", ha="center", va="center", fontsize=8.5, color="#1565C0", rotation=90)

    # Batch no -> summary -> end
    sum_y, end_y = 1.8, 0.8
    draw_box(ax, cx, sum_y, 5.2, 0.82, "生成批量汇总\n30 次成功率 / 均值 / 标准差 / 报告", fc="#E0F2F1", ec="#00695C", fontsize=8.5)
    draw_box(ax, cx, end_y, 2.2, 0.55, "结束", fc="#ECEFF1", ec="#546E7A", fontsize=9)
    curved_arrow(ax, cx - 1.45, dy_batch, cx - 3.5, sum_y, rad=0.35, color="#00695C", lw=1.4, label="否", label_offset=(-0.3, 0.4), fontsize=8)
    arrow(ax, cx, sum_y - 0.45, cx, end_y + 0.32)

    # Legend box
    draw_box(
        ax,
        12.2,
        18.8,
        3.2,
        1.6,
        "图例\n蓝=主控制链  紫=实验输出\n红=失误/循环  绿=评估汇总",
        fc="#FAFAFA",
        ec="#9E9E9E",
        fontsize=7.5,
    )
    return save_fig("02_control_flow")


def fig_state_machine() -> Path:
    fig, ax = plt.subplots(figsize=(13, 7))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 7)
    ax.axis("off")
    ax.set_title("图3  踢球动作状态图（FSM）", fontsize=14, fontweight="bold", pad=12)

    main_states = [
        ("IDLE", 0.8),
        ("PREPARE", 2.0),
        ("SHIFT_WEIGHT", 3.2),
        ("LIFT_LEG", 4.4),
        ("BACK_SWING", 5.6),
        ("FORWARD_SWING", 6.8),
        ("CONTACT", 8.0),
        ("RETRACT", 9.2),
        ("RECOVER", 10.4),
        ("STABLE", 11.6),
    ]
    labels = {
        "PREPARE": "准备",
        "SHIFT_WEIGHT": "重心转移/支撑",
        "LIFT_LEG": "抬腿",
        "BACK_SWING": "后摆",
        "FORWARD_SWING": "前摆",
        "CONTACT": "触球",
        "RETRACT": "收腿",
        "RECOVER": "恢复",
        "STABLE": "稳定",
    }
    y_main = 4.5
    for name, x in main_states:
        sub = labels.get(name, "")
        text = f"{name}\n({sub})" if sub else name
        draw_box(ax, x, y_main, 1.05, 0.85, text, fc="#E8F5E9", ec="#2E7D32", fontsize=7.5)
    for i in range(len(main_states) - 1):
        x1 = main_states[i][1] + 0.55
        x2 = main_states[i + 1][1] - 0.55
        arrow(ax, x1, y_main, x2, y_main)

    # exception states
    draw_box(ax, 6.0, 1.5, 1.4, 0.7, "FAILED\n(超时/异常)", fc="#FFEBEE", ec="#C62828")
    draw_box(ax, 9.5, 1.5, 1.4, 0.7, "STOPPED\n(安全停止)", fc="#FFF8E1", ec="#F9A825")
    for x in [2.0, 3.2, 4.4, 5.6, 6.8, 8.0, 9.2, 10.4]:
        ax.plot([x, 6.0], [y_main - 0.45, 1.85], "--", color="#EF9A9A", lw=0.8, alpha=0.6)
    ax.text(6.0, 2.35, "任意活动状态\n可 STOP → STOPPED\nRESET → IDLE", ha="center", fontsize=8, color="#616161")
    ax.text(0.5, 6.2, "作业阶段对应：准备 → 支撑 → 摆腿(抬/后/前) → 触球 → 收腿 → 恢复", fontsize=9, color="#37474F")
    return save_fig("03_state_machine")


def fig_algorithm_pipeline() -> Path:
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 5)
    ax.axis("off")
    ax.set_title("图4  控制算法链路", fontsize=14, fontweight="bold", pad=12)
    layers = [
        (1.0, 3.5, "① 关键帧\nYAML 各阶段\n关节目标角"),
        (3.0, 3.5, "② 五次多项式\n轨迹插值\nq(t), dq(t)"),
        (5.0, 3.5, "③ PD 控制\nτ=Kp·e+Kd·ė\n力矩限幅"),
        (7.0, 3.5, "④ 平衡反馈\nroll/pitch 修正\n限幅叠加"),
        (9.0, 3.5, "⑤ 触球门控\n(MuJoCo)\n阶段+脚碰撞"),
    ]
    for x, y, t in layers:
        draw_box(ax, x, y, 1.7, 1.3, t, fc="#F3E5F5", ec="#6A1B9A")
    for i in range(len(layers) - 1):
        arrow(ax, layers[i][0] + 0.9, layers[i][1], layers[i + 1][0] - 0.9, layers[i + 1][1])
    draw_box(ax, 5.0, 1.2, 4.5, 0.9, "方向映射 direction_deg  |  力度映射 strength  |  chip/flat 模式分支", fc="#E0F2F1", ec="#00695C")
    arrow(ax, 5.0, 2.75, 5.0, 1.7)
    return save_fig("04_algorithm_pipeline")


def fig_experiment_success_rates() -> Path:
    env_specs = [
        ("T1 stable\n(30次)", ROOT / "outputs/t1_stable_batch_summary.json", "summary"),
        ("球场平射\n(30次)", ROOT / "outputs/videos/field_batch/field_batch_summary.json", "field"),
        ("Mock\n(30次)", ROOT / "outputs/reports/summary_mock_batch_30.json", "summary"),
        ("MuJoCo占位\n(30次)", ROOT / "outputs/reports/summary_mujoco_kick_30.json", "summary"),
    ]
    metric_keys = [
        ("contact_success_rate", "触球"),
        ("direction_success_rate", "方向"),
        ("goal_success_rate", "进球"),
        ("stability_success_rate", "稳定"),
    ]
    env_names: list[str] = []
    matrix: list[list[float]] = []
    for label, path, kind in env_specs:
        data = _load_json(path)
        if not data:
            continue
        env_names.append(label)
        row: list[float] = []
        if kind == "field" and isinstance(data, dict):
            reports = data.get("reports", [])
            n = len(reports) or int(data.get("trials", 30))
            row = [
                _bool_rate(reports, "contact_success") or 100 * float(data.get("goal_rate", 0)),
                _bool_rate(reports, "direction_success") or 100 * float(data.get("goal_rate", 0)),
                100.0 * float(data.get("goal_count", 0)) / n if n else 0,
                _bool_rate(reports, "stability_success") or 100 * (1 - float(data.get("fall_count", 0)) / n),
            ]
        elif isinstance(data, dict):
            rates = data.get("success_rates", data)
            for key, _ in metric_keys:
                val = rates.get(key.replace("_rate", "") if key.endswith("_rate") else key)
                if val is None:
                    val = data.get(key, 0)
                row.append(float(val) * (100.0 if float(val) <= 1.0 else 1.0))
        matrix.append(row)

    fig, ax = plt.subplots(figsize=(11, 5.5))
    x = np.arange(len(metric_keys))
    w = 0.8 / max(len(env_names), 1)
    colors = ["#1976D2", "#43A047", "#FF7043", "#7B1FA2"]
    for i, (ename, vals) in enumerate(zip(env_names, matrix)):
        offset = (i - (len(env_names) - 1) / 2) * w
        bars = ax.bar(x + offset, vals, w, label=ename, color=colors[i % len(colors)])
        ax.bar_label(bars, fmt="%.0f%%", fontsize=6, padding=2)
    ax.set_ylim(0, 115)
    ax.set_ylabel("成功率 (%)")
    ax.set_title("图5  多环境实验成功率对比（实时读取 JSON）", fontsize=13, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels([m[1] for m in metric_keys])
    ax.axhline(90, color="#E53935", ls="--", lw=1, alpha=0.7)
    ax.legend(fontsize=7, loc="lower right")
    ax.grid(axis="y", alpha=0.3)
    _annotate_source(fig, "t1_stable/field/mock/mujoco summary JSON")
    return save_fig("05_experiment_success_rates")


def fig_t1_metrics() -> Path:
    csv_path = ROOT / "outputs/t1_stable_batch.csv"
    rows = _read_csv_rows(csv_path)
    summary = _load_json(ROOT / "outputs/t1_stable_batch_summary.json")
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle("图6  T1 稳定配置批量指标分布", fontsize=13, fontweight="bold")
    if rows:
        dist = [float(r["direction_error_deg"]) for r in rows]
        dist2 = [float(r["ball_distance"]) for r in rows]
        seeds = [int(r["seed"]) for r in rows]
        ax = axes[0]
        ax.scatter(seeds, dist, c="#1565C0", s=40, alpha=0.8, edgecolors="white")
        ax.axhline(float(summary.get("mean_direction_error_deg", np.mean(dist))), color="#C62828", ls="--", label="均值")
        ax.axhline(20, color="#FF9800", ls=":", label="容差 20°")
        ax.set_xlabel("Seed")
        ax.set_ylabel("方向误差 (°)")
        ax.set_title(f"30 trials 方向误差（n={len(rows)}）")
        ax.legend(fontsize=8)
        ax.grid(alpha=0.3)
        ax2 = axes[1]
        ax2.hist(dist2, bins=8, color="#00838F", edgecolor="white", alpha=0.85)
        ax2.axvline(float(summary.get("mean_ball_distance", np.mean(dist2))), color="#C62828", ls="--", label="均值")
        ax2.set_xlabel("球移动距离 (m)")
        ax2.set_ylabel("频次")
        ax2.set_title("球距分布直方图")
        ax2.legend(fontsize=8)
        ax2.grid(axis="y", alpha=0.3)
    _annotate_source(fig, "t1_stable_batch.csv + summary.json")
    plt.tight_layout()
    return save_fig("06_t1_metrics")


def fig_chip_metrics() -> Path:
    data = _load_json(ROOT / "outputs/videos/chip_batch/chip_batch_summary.json")
    items = data if isinstance(data, list) else (data.get("reports", []) if isinstance(data, dict) else [])
    if not items:
        return save_fig("07_chip_metrics")
    ids = [it.get("experiment_id", f"chip-{i}") for i, it in enumerate(items)]
    peak_h = [float(it.get("ball_peak_height", 0)) for it in items]
    cross_h = [float(it.get("goal_crossing_height", 0) or 0) for it in items]
    vz = [float(it.get("maximum_ball_z_speed", 0)) for it in items]
    speed = [float(it.get("maximum_ball_speed", 0)) for it in items]
    fig, axes = plt.subplots(1, 3, figsize=(14, 5))
    fig.suptitle("图7  高踢/挑射指标（chip_batch_summary.json 实时读取）", fontsize=13, fontweight="bold")
    x = np.arange(len(ids))
    w = 0.35
    axes[0].bar(x - w / 2, peak_h, w, label="峰高", color="#FF7043")
    if any(cross_h):
        axes[0].bar(x + w / 2, cross_h, w, label="过门高度 cross_z", color="#AB47BC")
    axes[0].axhline(1.8, color="#C62828", ls="--", label="横梁 1.8m")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(ids, rotation=15, fontsize=8)
    axes[0].set_ylabel("高度 (m)")
    axes[0].legend(fontsize=7)
    axes[0].grid(axis="y", alpha=0.3)
    axes[1].bar(x - w / 2, vz, w, label="z向球速", color="#5C6BC0")
    axes[1].bar(x + w / 2, speed, w, label="最大球速", color="#26A69A", alpha=0.8)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(ids, rotation=15, fontsize=8)
    axes[1].set_ylabel("速度 (m/s)")
    axes[1].legend(fontsize=8)
    axes[1].grid(axis="y", alpha=0.3)
    ax3 = axes[2]
    ax3.axis("off")
    lines = [
        "文字分析（自动生成摘要）",
        f"• 试验数: {len(items)}，chip_success: {sum(1 for it in items if it.get('chip_success'))}/{len(items)}",
        f"• 峰高均值: {np.mean(peak_h):.2f} m（接近横梁 1.8 m）",
    ]
    if any(cross_h):
        lines.append(f"• 过门高度均值: {np.mean([c for c in cross_h if c]):.2f} m")
        lines.append("• 侧视 side_wide 可见球沿上沿入网")
    lines.append("• 数据源: outputs/videos/chip_batch/chip_batch_summary.json")
    ax3.text(0.05, 0.95, "\n".join(lines), va="top", fontsize=9, family="sans-serif")
    _annotate_source(fig, "chip_batch_summary.json")
    plt.tight_layout()
    return save_fig("07_chip_metrics")


def fig_chip_tuning_evolution() -> Path:
    """图19: chip 调参阶段峰高/过门高度演进."""
    stages = [
        ("A3 前\n(备份)", 1.35, 1.05),
        ("A3 初版\n(过低)", 0.48, 0.45),
        ("中间版", 0.86, 0.70),
        ("弹道调高", 1.80, 1.57),
        ("最终\n(3/3)", 1.77, 1.58),
    ]
    labels = [s[0] for s in stages]
    peak = [s[1] for s in stages]
    cross = [s[2] for s in stages]
    fig, ax = plt.subplots(figsize=(11, 5.5))
    x = np.arange(len(labels))
    ax.plot(x, peak, "o-", color="#FF7043", lw=2.5, markersize=9, label="峰高 (m)")
    ax.plot(x, cross, "s-", color="#7B1FA2", lw=2.5, markersize=9, label="过门高度 (m)")
    ax.axhline(1.8, color="#C62828", ls="--", lw=1.5, label="横梁 1.8 m")
    ax.axhspan(1.4, 1.75, alpha=0.12, color="#4CAF50", label="目标过门区间")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylabel("高度 (m)")
    ax.set_title("图19  chip 调参演进：峰高与过门高度", fontsize=13, fontweight="bold")
    ax.legend(loc="lower right", fontsize=8)
    ax.grid(alpha=0.3)
    ax.text(
        0.02,
        0.02,
        "用户反馈「过门偏低」→ 提高 loft/impulse/z_boost\n"
        "用户反馈「动作不仿真/收腿抽帧」→ quintic 连续收腿",
        transform=ax.transAxes,
        fontsize=8,
        color="#37474F",
        bbox=dict(boxstyle="round", fc="#ECEFF1", ec="#90A4AE"),
    )
    _annotate_source(fig, "chip_batch_summary*.json + 调参记录")
    plt.tight_layout()
    return save_fig("19_chip_tuning_evolution")


def fig_motion_realism_pipeline() -> Path:
    """图20: 动作真实感改进管线."""
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")
    ax.set_title("图20  动作真实感改进：问题 → 根因 → 解法", fontsize=13, fontweight="bold", pad=12)
    rows = [
        ("触球瞬间腿弹出", "env snap 一帧跳变", "控制器 quintic 收腿 0.52s", "#FFEBEE", "#C62828"),
        ("相位边界顿挫", "smoothstep 速度归零", "phase_continuous + quintic", "#FFF3E0", "#EF6C00"),
        ("木偶感", "kinematic qvel=0", "t1_kinematic_blend=0.82", "#E8F5E9", "#2E7D32"),
        ("戳固定球", "全程锁球", "前摆释放球锚", "#E3F2FD", "#1565C0"),
        ("收腿像抽帧", "env+FSM 双路控制", "begin_post_contact_retract 统一", "#F3E5F5", "#7B1FA2"),
        ("躯干僵硬", "hard base anchor", "soft orient blend", "#ECEFF1", "#455A64"),
    ]
    y = 5.2
    for problem, cause, fix, fc, ec in rows:
        draw_box(ax, 1.2, y, 2.2, 0.75, problem, fc=fc, ec=ec, fontsize=8)
        arrow(ax, 2.3, y, 3.5, y)
        draw_box(ax, 4.8, y, 2.0, 0.75, cause, fc="#FAFAFA", ec="#757575", fontsize=8)
        arrow(ax, 5.8, y, 7.0, y)
        draw_box(ax, 8.2, y, 2.2, 0.75, fix, fc="#E8F5E9", ec="#2E7D32", fontsize=8)
        y -= 0.85
    ax.text(
        5.0,
        0.25,
        "涉及: t1_kick_controller.py · t1_kick_targets.py · mujoco_env.py · t1_chip_kick.yaml",
        ha="center",
        fontsize=9,
        color="#616161",
    )
    _annotate_source(fig, "开发过程记录 / project_report.md §6.5")
    plt.tight_layout()
    return save_fig("20_motion_realism_pipeline")


def fig_goal_tuning_route_b() -> Path:
    """图22: 困难 Mock 路线 B — strength 调参 goal_success."""
    data = _load_json(ROOT / "outputs/goal_tuning_comparison.json")
    if not isinstance(data, list) or not data:
        return save_fig("22_goal_tuning")
    labels = []
    goals = []
    for item in data:
        v = item.get("variant", "?")
        short = v.replace("residual_kick_hard", "hard").replace("_", "\n")
        labels.append(short)
        goals.append(100.0 * float(item.get("goal_success", 0)))
    fig, ax = plt.subplots(figsize=(10, 5))
    colors = ["#C62828" if g < 50 else "#43A047" if g >= 95 else "#FB8C00" for g in goals]
    bars = ax.bar(range(len(labels)), goals, color=colors, edgecolor="#37474F", linewidth=0.8)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylabel("goal_success (%)")
    ax.set_ylim(0, 110)
    ax.axhline(90, color="#1565C0", ls="--", alpha=0.7, label="90% 参考线")
    ax.set_title("图22  路线 B：困难 Mock 规则基线 goal_success 调参", fontsize=13, fontweight="bold")
    for bar, g in zip(bars, goals):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1, f"{g:.1f}%", ha="center", fontsize=9)
    ax.text(
        0.98,
        0.02,
        "hard(0.75): 17× short_of_goal_line\ns090: 写入 residual_kick_hard.yaml",
        transform=ax.transAxes,
        ha="right",
        fontsize=8,
        bbox=dict(boxstyle="round", fc="#FFFDE7", ec="#F9A825"),
    )
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    _annotate_source(fig, "goal_tuning_comparison.json")
    plt.tight_layout()
    return save_fig("22_goal_tuning")


def fig_docs_outputs_index() -> Path:
    """图23: 项目文档与实验输出索引（基于 docs/ + outputs/ 全量检索）."""
    fig, ax = plt.subplots(figsize=(12, 7))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 7)
    ax.axis("off")
    ax.set_title("图23  docs/ 与 outputs/ 文件索引（报告 v3.0 数据源）", fontsize=13, fontweight="bold")
    draw_box(ax, 2.5, 6.2, 4.5, 0.55, "docs/ 工程文档（18 个 Markdown）", fc="#E3F2FD", ec="#1565C0", fontsize=10)
    docs_left = [
        "SRS · 架构 · 详细设计 · 接口",
        "测试/验收计划 · 验收报告",
        "失败分析 · stable/稳定性报告",
        "RL/goal 调参 · chip/对话总结",
        "field/live · project_report.md",
    ]
    for i, line in enumerate(docs_left):
        ax.text(0.3, 5.5 - i * 0.45, f"• {line}", fontsize=8.5, color="#37474F")
    draw_box(ax, 7.5, 6.2, 4.5, 0.55, "outputs/ 实验产物（62+ 文件）", fc="#E8F5E9", ec="#2E7D32", fontsize=10)
    out_right = [
        "trials.csv · summary.json/md",
        "t1_stable_batch_summary.json",
        "chip/field_batch_summary.json",
        "rl_hard/ · goal_tuning/",
        "report_figures/ · videos/",
    ]
    for i, line in enumerate(out_right):
        ax.text(5.3, 5.5 - i * 0.45, f"• {line}", fontsize=8.5, color="#37474F")
    draw_box(ax, 5.0, 2.8, 8.5, 2.2, "scripts/（33）+ project3_kick_control/（69）\n"
            "generate_project_report_docx.py 读取 JSON/CSV/MP4 实时出图", fc="#FFF3E0", ec="#EF6C00", fontsize=9)
    draw_box(ax, 5.0, 0.9, 8.5, 1.2, "本报告 v3.0：已检索上述全部路径后重写\n144 pytest · T1 30/30 · Field 30/30 · Chip 3/3", fc="#F3E5F5", ec="#7B1FA2", fontsize=9)
    _annotate_source(fig, "Glob docs/* outputs/* scripts/*")
    plt.tight_layout()
    return save_fig("23_docs_outputs_index")


def fig_failure_timeline() -> Path:
    variants = _load_json(ROOT / "outputs/t1_stability_comparison.json")
    if not isinstance(variants, list) or not variants:
        fig, ax = plt.subplots(figsize=(10, 4.5))
        ax.axis("off")
        ax.set_title("图8  稳定性修复（comparison.json 缺失）")
        return save_fig("08_failure_fix")
    names = [v.get("variant", "?") for v in variants]
    fell = [1 if v.get("robot_fell") else 0 for v in variants]
    stab = [1 if v.get("stability_success") else 0 for v in variants]
    goal = [1 if v.get("goal_success") else 0 for v in variants]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle("图8  稳定性调参对比 & RECOVER 跌倒修复", fontsize=13, fontweight="bold")
    x = np.arange(len(names))
    w = 0.25
    axes[0].bar(x - w, stab, w, label="稳定成功", color="#43A047")
    axes[0].bar(x, goal, w, label="进球", color="#1976D2")
    axes[0].bar(x + w, fell, w, label="跌倒", color="#C62828")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(names, rotation=25, ha="right", fontsize=7)
    axes[0].set_ylabel("0/1 指标")
    axes[0].legend(fontsize=8)
    axes[0].grid(axis="y", alpha=0.3)
    ax2 = axes[1]
    draw_box(ax2, 0.5, 0.72, 0.88, 0.38, "修复前 t1_kick.yaml\nstrength=0.75 · 恢复时序偏短", fc="#FFEBEE", ec="#C62828", fontsize=9)
    draw_box(ax2, 0.5, 0.28, 0.88, 0.38, "修复后 t1_kick_stable.yaml\n30/30 零跌倒", fc="#E8F5E9", ec="#2E7D32", fontsize=9)
    ax2.annotate("", xy=(0.5, 0.52), xytext=(0.5, 0.62), arrowprops=dict(arrowstyle="->", color="#1565C0", lw=2))
    ax2.set_xlim(0, 1)
    ax2.set_ylim(0, 1)
    ax2.axis("off")
    _annotate_source(fig, "t1_stability_comparison.json")
    plt.tight_layout()
    return save_fig("08_failure_fix")


def extract_video_frame(video: Path, out: Path, seconds: float = 2.0) -> bool:
    if not video.exists():
        return False
    try:
        import cv2

        cap = cv2.VideoCapture(str(video))
        if not cap.isOpened():
            return False
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(fps * seconds))
        ok, frame = cap.read()
        cap.release()
        if ok and frame is not None:
            cv2.imwrite(str(out), frame)
            return out.exists()
    except Exception:
        pass
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        try:
            ts = f"00:00:{int(seconds):02d}"
            subprocess.run(
                [ffmpeg, "-y", "-ss", ts, "-i", str(video), "-vframes", "1", "-q:v", "2", str(out)],
                check=True,
                capture_output=True,
            )
            return out.exists()
        except (subprocess.CalledProcessError, FileNotFoundError):
            pass
    return False


def _load_json(path: Path) -> dict | list:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def _read_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _annotate_source(fig, source: str) -> None:
    fig.text(
        0.99, 0.01, f"数据源: {source}", ha="right", va="bottom",
        fontsize=7, color="#757575", transform=fig.transFigure,
    )


def _bool_rate(rows: list[dict], key: str) -> float:
    if not rows:
        return 0.0
    return 100.0 * sum(1 for r in rows if str(r.get(key, "")).lower() == "true") / len(rows)


def _moving_average(values: list[float], window: int = 10) -> list[float]:
    if not values:
        return []
    return [
        sum(values[max(0, i - window + 1) : i + 1]) / min(i + 1, window) for i in range(len(values))
    ]


def fig_rl_training_curve() -> Path:
    """Regenerate RL training curve from JSON (prefer rl_hard with real variance)."""
    hard_path = ROOT / "outputs" / "rl_hard" / "training_rewards.json"
    simple_path = ROOT / "outputs" / "rl" / "training_rewards.json"
    use_hard = hard_path.exists()
    data = _load_json(hard_path if use_hard else simple_path)
    rewards = data.get("episode_rewards", []) if isinstance(data, dict) else []
    if not rewards:
        return save_fig("09_rl_training_curve")

    rewards_arr = np.array(rewards, dtype=float)
    ma = _moving_average(rewards, window=10)
    episodes = np.arange(1, len(rewards) + 1)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    fig.suptitle("图9  残差 PPO 训练奖励曲线", fontsize=14, fontweight="bold", y=1.02)

    # Left: main training curve (rl_hard)
    ax = axes[0]
    ax.plot(episodes, rewards_arr, alpha=0.35, color="#90CAF9", lw=1, label="每回合回报")
    ax.plot(episodes, ma, color="#1565C0", lw=2.2, label="10 回合滑动均值")
    ax.fill_between(episodes, rewards_arr.min(), rewards_arr.max(), alpha=0.06, color="#1565C0")
    ax.axhline(rewards_arr.mean(), color="#EF6C00", ls="--", lw=1.2, label=f"均值 {rewards_arr.mean():.1f}")
    ax.set_xlabel("训练回合 (Episode / Rollout)")
    ax.set_ylabel("累计回报 (Reward)")
    ax.set_title("困难 Mock 配置 (rl_hard, 64 rollouts)", fontsize=11)
    ax.legend(loc="lower right", fontsize=8)
    ax.grid(alpha=0.3)
    ax.text(
        0.02,
        0.02,
        f"范围 {rewards_arr.min():.0f} ~ {rewards_arr.max():.0f}",
        transform=ax.transAxes,
        fontsize=8,
        color="#616161",
    )

    # Right: simple mock saturation explanation
    ax2 = axes[1]
    simple = _load_json(simple_path).get("episode_rewards", [])
    if simple:
        s_arr = np.array(simple, dtype=float)
        ax2.plot(np.arange(1, len(s_arr) + 1), s_arr, "o-", color="#C62828", lw=2, markersize=5)
        ax2.set_ylim(s_arr[0] - 5, s_arr[0] + 5)
        ax2.set_title("简单 Mock (rl) — 回报饱和", fontsize=11)
        ax2.set_xlabel("训练回合")
        ax2.set_ylabel("累计回报")
        ax2.grid(alpha=0.3)
        ax2.text(
            0.5,
            0.15,
            "13 个 rollout 回报恒为 874.22\n"
            "→ 旧图呈一条直线\n"
            "→ 报告已改用 rl_hard 数据重绘",
            transform=ax2.transAxes,
            ha="center",
            fontsize=9,
            color="#C62828",
            bbox=dict(boxstyle="round", fc="#FFEBEE", ec="#C62828", alpha=0.9),
        )
    else:
        ax2.axis("off")
        ax2.text(0.5, 0.5, "无简单 Mock 数据", ha="center", va="center")

    plt.tight_layout()
    return save_fig("09_rl_training_curve")


def fig_rl_eval_compare() -> Path:
    """Regenerate baseline vs residual PPO evaluation comparison."""
    baseline_path = ROOT / "outputs" / "rl_hard" / "evaluation_report_baseline.json"
    residual_path = ROOT / "outputs" / "rl_hard" / "evaluation_report.json"
    baseline = _load_json(baseline_path)
    residual = _load_json(residual_path)
    b_eps = baseline.get("episodes", []) if isinstance(baseline, dict) else []
    r_eps = residual.get("episodes", []) if isinstance(residual, dict) else []
    if not b_eps or not r_eps:
        dst = ROOT / "outputs" / "rl_hard" / "evaluation_report.png"
        if dst.exists():
            out = FIG_DIR / "10_rl_eval_compare.png"
            shutil.copy2(dst, out)
            return out
        return save_fig("10_rl_eval_compare")

    def rate(eps: list, key: str) -> float:
        return 100.0 * sum(1 for e in eps if e.get(key)) / len(eps)

    metrics = [
        ("overall\n成功率", rate(b_eps, "overall_success"), rate(r_eps, "overall_success")),
        ("进球\n成功率", rate(b_eps, "goal_success"), rate(r_eps, "goal_success")),
        ("方向\n成功率", rate(b_eps, "direction_success"), rate(r_eps, "direction_success")),
        ("稳定\n成功率", rate(b_eps, "stability_success"), rate(r_eps, "stability_success")),
    ]
    b_rewards = [e["total_reward"] for e in b_eps]
    r_rewards = [e["total_reward"] for e in r_eps]
    b_dir = [e.get("direction_error_deg", 0) for e in b_eps]
    r_dir = [e.get("direction_error_deg", 0) for e in r_eps]

    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    fig.suptitle("图10  残差 PPO vs 规则基线评估对比 (rl_hard, 各 30 episodes)", fontsize=14, fontweight="bold")

    # Top-left: success rate bars
    ax = axes[0, 0]
    labels = [m[0] for m in metrics]
    x = np.arange(len(labels))
    w = 0.35
    b1 = ax.bar(x - w / 2, [m[1] for m in metrics], w, label="规则基线 (零残差)", color="#43A047")
    b2 = ax.bar(x + w / 2, [m[2] for m in metrics], w, label="残差 PPO", color="#1565C0")
    ax.set_ylim(0, 110)
    ax.set_ylabel("成功率 (%)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9)
    ax.legend(fontsize=8)
    ax.set_title("四类成功率对比")
    ax.bar_label(b1, fmt="%.0f%%", fontsize=7)
    ax.bar_label(b2, fmt="%.0f%%", fontsize=7)
    ax.grid(axis="y", alpha=0.3)

    # Top-right: reward distribution
    ax = axes[0, 1]
    ax.boxplot([b_rewards, r_rewards], tick_labels=["规则基线", "残差 PPO"], patch_artist=True,
               boxprops=dict(facecolor="#E3F2FD"), medianprops=dict(color="#C62828", lw=2))
    ax.set_ylabel("评估回报 total_reward")
    ax.set_title("30 次评估回报分布")
    ax.grid(axis="y", alpha=0.3)

    # Bottom-left: direction error
    ax = axes[1, 0]
    ax.scatter(range(1, len(b_dir) + 1), b_dir, alpha=0.6, s=25, label="规则基线", color="#43A047")
    ax.scatter(range(1, len(r_dir) + 1), r_dir, alpha=0.6, s=25, label="残差 PPO", color="#1565C0")
    ax.axhline(np.mean(b_dir), color="#43A047", ls="--", lw=1)
    ax.axhline(np.mean(r_dir), color="#1565C0", ls="--", lw=1)
    ax.set_xlabel("评估 Episode")
    ax.set_ylabel("方向误差 (°)")
    ax.set_title("方向误差逐回合对比")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)

    # Bottom-right: summary text
    ax = axes[1, 1]
    ax.axis("off")
    summary = (
        "困难 Mock 配置\n"
        f"(success_prob=0.75, 方向噪声 5°)\n\n"
        f"规则基线 mean_reward = {np.mean(b_rewards):.1f}\n"
        f"残差 PPO   mean_reward = {np.mean(r_rewards):.1f}\n\n"
        f"进球率：基线 {rate(b_eps, 'goal_success'):.1f}%  vs  "
        f"残差 {rate(r_eps, 'goal_success'):.1f}%\n"
        f"方向误差：基线 {np.mean(b_dir):.2f}°  vs  "
        f"残差 {np.mean(r_dir):.2f}°\n\n"
        "结论：残差 PPO 尚未稳定超越规则基线\n"
        "部分指标（进球率、方向误差）劣于零残差"
    )
    ax.text(
        0.5,
        0.5,
        summary,
        ha="center",
        va="center",
        fontsize=10,
        bbox=dict(boxstyle="round,pad=0.8", fc="#FFFDE7", ec="#F9A825"),
    )

    plt.tight_layout()
    return save_fig("10_rl_eval_compare")


def fig_field_role_analysis() -> Path:
    data = _load_json(ROOT / "outputs/videos/field_batch/field_batch_summary.json")
    reports = data.get("reports", []) if isinstance(data, dict) else []
    if not reports:
        return save_fig("14_field_role_analysis")
    roles: dict[str, list[bool]] = {}
    speeds: dict[str, list[float]] = {}
    for r in reports:
        role = r.get("role", "未知")
        roles.setdefault(role, []).append(bool(r.get("goal_success")))
        speeds.setdefault(role, []).append(float(r.get("maximum_ball_speed", 0)))
    role_names = sorted(roles.keys())
    goal_rates = [100.0 * sum(roles[k]) / len(roles[k]) for k in role_names]
    mean_speed = [float(np.mean(speeds[k])) for k in role_names]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle("图14  球场平射：战术站位进球率与球速", fontsize=13, fontweight="bold")
    x = np.arange(len(role_names))
    bars = axes[0].bar(x, goal_rates, color="#43A047", width=0.6)
    axes[0].bar_label(bars, fmt="%.0f%%", fontsize=7)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(role_names, rotation=35, ha="right", fontsize=7)
    axes[0].set_ylim(0, 110)
    axes[0].set_ylabel("进球率 (%)")
    axes[0].grid(axis="y", alpha=0.3)
    axes[1].barh(role_names, mean_speed, color="#1565C0", alpha=0.85)
    axes[1].set_xlabel("平均最大球速 (m/s)")
    axes[1].grid(axis="x", alpha=0.3)
    _annotate_source(fig, "field_batch_summary.json")
    plt.tight_layout()
    return save_fig("14_field_role_analysis")


def fig_ball_trajectory_success() -> Path:
    ev = _load_json(ROOT / "outputs/t1_stability/baseline_repro.json")
    history = ev.get("state_history", []) if isinstance(ev, dict) else []
    world = [h for h in history if h.get("type") == "world"]
    if not world:
        return save_fig("15_ball_trajectory")
    times = [h["time"] for h in world]
    ball_x = [h["ball_position"][0] for h in world]
    ball_v = [np.linalg.norm(h.get("ball_velocity", [0, 0, 0])) for h in world]
    fsm = [h for h in history if h.get("type") == "fsm"]
    contact_t = next((h["time"] for h in fsm if h.get("state") == "CONTACT"), None)
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    fig.suptitle("图15  成功案例：球轨迹与速度时序", fontsize=13, fontweight="bold")
    axes[0].plot(times, ball_x, color="#1976D2", lw=2, marker="o", markersize=3)
    axes[0].axvline(4.0, color="#C62828", ls="--", alpha=0.7, label="球门线 x=4.0m")
    if contact_t is not None:
        axes[0].axvline(contact_t, color="#FF9800", ls=":", lw=2, label=f"CONTACT t={contact_t:.2f}s")
    axes[0].set_ylabel("球 x (m)")
    axes[0].legend(fontsize=8)
    axes[0].grid(alpha=0.3)
    axes[1].plot(times, ball_v, color="#00838F", lw=2)
    axes[1].set_xlabel("仿真时间 (s)")
    axes[1].set_ylabel("球速 (m/s)")
    axes[1].grid(alpha=0.3)
    _annotate_source(fig, "baseline_repro.json")
    plt.tight_layout()
    return save_fig("15_ball_trajectory")


def fig_failure_breakdown() -> Path:
    sources = [
        ROOT / "outputs/reports/summary_mock_batch_30.json",
        ROOT / "outputs/reports/summary_mujoco_kick_30.json",
        ROOT / "outputs/reports/summary_mujoco_default_3.json",
    ]
    counts: dict[str, int] = {}
    for path in sources:
        data = _load_json(path)
        if isinstance(data, dict):
            for reason, cnt in data.get("failure_breakdown", {}).items():
                counts[reason] = counts.get(reason, 0) + int(cnt)
    default3 = _load_json(ROOT / "outputs/reports/summary_mujoco_default_3.json")
    if isinstance(default3, dict) and default3.get("total_trials"):
        n_fail = int(default3["total_trials"]) - int(default3.get("success_counts", {}).get("overall_success", 0))
        if n_fail:
            counts["mujoco_model_missing"] = counts.get("mujoco_model_missing", 0) + n_fail
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle("图16  失误案例统计（failure_breakdown 汇总）", fontsize=13, fontweight="bold")
    if counts:
        labels = list(counts.keys())
        vals = list(counts.values())
        colors = ["#C62828", "#EF6C00", "#7B1FA2", "#546E7A"][: len(labels)]
        axes[0].pie(vals, labels=labels, autopct="%1.0f%%", colors=colors, startangle=90)
        axes[0].set_title("失误原因占比")
        axes[1].barh(labels, vals, color=colors)
        axes[1].set_xlabel("出现次数")
        for i, v in enumerate(vals):
            axes[1].text(v + 0.05, i, str(v), va="center", fontsize=9)
    _annotate_source(fig, "summary_mock/mujoco JSON")
    plt.tight_layout()
    return save_fig("16_failure_breakdown")


def fig_mock_failure_scatter() -> Path:
    path = ROOT / "outputs/goal_tuning/residual_kick_hard/logs/trials.csv"
    rows = _read_csv_rows(path)
    if not rows:
        rows = _read_csv_rows(ROOT / "outputs/logs/trials.csv")
    fig, ax = plt.subplots(figsize=(9, 6))
    if not rows:
        ax.text(0.5, 0.5, "无 CSV 数据", ha="center", va="center")
        return save_fig("17_mock_failure_scatter")
    ok_x, ok_y, fail_x, fail_y, fail_reasons = [], [], [], [], []
    for r in rows:
        x = float(r.get("direction_error_deg", 0) or 0)
        y = float(r.get("ball_distance", 0) or 0)
        reason = (r.get("failure_reason") or "").strip()
        overall = str(r.get("overall_success", "")).lower() == "true"
        if reason:
            fail_x.append(x)
            fail_y.append(y)
            fail_reasons.append(reason.replace("mock_", ""))
        elif overall:
            ok_x.append(x)
            ok_y.append(y)
    ax.scatter(ok_x, ok_y, c="#43A047", s=50, alpha=0.7, label=f"无失误 ({len(ok_x)})", edgecolors="white")
    ax.scatter(fail_x, fail_y, c="#C62828", s=80, marker="X", label=f"有 failure_reason ({len(fail_x)})", edgecolors="black")
    for x, y, reason in zip(fail_x, fail_y, fail_reasons):
        ax.annotate(reason, (x, y), textcoords="offset points", xytext=(5, 5), fontsize=7, color="#C62828")
    ax.axvline(20, color="#FF9800", ls="--", alpha=0.6, label="方向容差 20°")
    ax.set_xlabel("方向误差 (°)")
    ax.set_ylabel("球移动距离 (m)")
    ax.set_title("图17  失误案例散点（方向误差 × 球距）", fontsize=13, fontweight="bold")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    _annotate_source(fig, str(path.relative_to(ROOT)))
    return save_fig("17_mock_failure_scatter")


def fig_env_metrics_compare() -> Path:
    specs = [
        ("T1 stable", ROOT / "outputs/t1_stable_batch_summary.json"),
        ("Field", ROOT / "outputs/videos/field_batch/field_batch_summary.json"),
        ("Mock", ROOT / "outputs/reports/summary_mock_batch_30.json"),
    ]
    fig, ax = plt.subplots(figsize=(10, 5))
    labels = ["整体成功", "进球", "稳定"]
    x = np.arange(len(labels))
    w = 0.25
    for i, (name, path) in enumerate(specs):
        data = _load_json(path)
        if not isinstance(data, dict):
            continue
        if "goal_rate" in data:
            n = max(int(data.get("trials", 1)), 1)
            vals = [
                100 * float(data.get("overall_success_count", 0)) / n,
                100 * float(data.get("goal_rate", 0)),
                100 * (1 - float(data.get("fall_count", 0)) / n),
            ]
        else:
            rates = data.get("success_rates", {})
            vals = [100 * float(rates.get(k, 0)) for k in ("overall_success", "goal_success", "stability_success")]
        ax.bar(x + (i - 1) * w, vals, w, label=name)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 110)
    ax.set_ylabel("成功率 (%)")
    ax.set_title("图18  核心指标跨环境对比", fontsize=13, fontweight="bold")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    _annotate_source(fig, "各环境 summary JSON")
    return save_fig("18_env_metrics_compare")


def resolve_t1_v1_live_root() -> Path | None:
    """Locate first-attempt project (E:/T1) across Windows/WSL path styles."""
    candidates = [
        Path("/mnt/e/T1"),
        Path("E:/T1"),
        Path("E:\\T1"),
        ROOT.parent / "T1",
    ]
    for root in candidates:
        csv_path = root / "outputs/eval_30/20260708_043046/trials.csv"
        if csv_path.exists():
            return root
    return None


def ensure_t1_v1_snapshot() -> Path:
    """Sync E:/T1 experiment files into outputs/t1_v1_first_attempt/ for reproducible reports."""
    eval_snap = T1_V1_SNAPSHOT / "eval_30" / "20260708_043046"
    rl_snap = T1_V1_SNAPSHOT / "rl_metrics"
    eval_snap.mkdir(parents=True, exist_ok=True)
    rl_snap.mkdir(parents=True, exist_ok=True)

    live = resolve_t1_v1_live_root()
    if live is not None:
        src_eval = live / "outputs/eval_30/20260708_043046"
        for name in ("summary.json", "trials.csv", "stats.md"):
            sp, dp = src_eval / name, eval_snap / name
            if sp.exists() and (not dp.exists() or sp.stat().st_mtime > dp.stat().st_mtime):
                shutil.copy2(sp, dp)
        for sub in sorted((live / "outputs").glob("rl_kick_balanced_v*")):
            if not sub.is_dir() or sub.name.endswith("_smoke"):
                continue
            metrics = sub / "eval_final" / "metrics.json"
            if metrics.exists():
                dst = rl_snap / f"{sub.name}.json"
                if not dst.exists() or metrics.stat().st_mtime > dst.stat().st_mtime:
                    shutil.copy2(metrics, dst)
    return T1_V1_SNAPSHOT


def _t1_v1_eval_dir() -> Path:
    ensure_t1_v1_snapshot()
    return T1_V1_SNAPSHOT / "eval_30" / "20260708_043046"


def _t1_v1_eval_csv() -> list[dict]:
    return _read_csv_rows(_t1_v1_eval_dir() / "trials.csv")


def _t1_v1_eval_summary() -> dict:
    data = _load_json(_t1_v1_eval_dir() / "summary.json")
    return data if isinstance(data, dict) else {}


def _t1_v1_rl_eval_rates() -> list[tuple[str, float, float]]:
    """Return (version, success_rate%, fall_rate%) from snapshot or live RL metrics."""
    ensure_t1_v1_snapshot()
    rl_snap = T1_V1_SNAPSHOT / "rl_metrics"
    out: list[tuple[str, float, float]] = []
    for mpath in sorted(rl_snap.glob("rl_kick_balanced_v*.json")):
        data = _load_json(mpath)
        if not isinstance(data, dict) or "success_rate" not in data:
            continue
        ver = mpath.stem.replace("rl_kick_balanced_", "")
        sr = 100.0 * float(data["success_rate"])
        fr = 100.0 * float(data.get("fall_rate", 0))
        out.append((ver, sr, fr))
    if out:
        return out
    live = resolve_t1_v1_live_root()
    if live is None:
        return []
    for sub in sorted((live / "outputs").glob("rl_kick_balanced_v*")):
        if not sub.is_dir() or sub.name.endswith("_smoke"):
            continue
        data = _load_json(sub / "eval_final" / "metrics.json")
        if not isinstance(data, dict) or "success_rate" not in data:
            continue
        ver = sub.name.replace("rl_kick_balanced_", "")
        out.append((ver, 100.0 * float(data["success_rate"]), 100.0 * float(data.get("fall_rate", 0))))
    return out


def fig_t1_v1_approach() -> Path:
    """图24: E:/T1 第一次尝试技术路线与局限."""
    fig, ax = plt.subplots(figsize=(12, 6.5))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 6.5)
    ax.axis("off")
    ax.set_title("图24  第一次尝试 E:/T1 技术路线与主要局限", fontsize=13, fontweight="bold", pad=10)
    draw_box(ax, 2.0, 5.0, 3.2, 0.9, "YAML config\nkick_flat.yaml", fc="#E3F2FD", ec="#1565C0")
    draw_box(ax, 5.5, 5.0, 3.0, 0.9, "MuJoCoSoccerEnv\n直接加载 T1+球+门", fc="#E3F2FD", ec="#1565C0")
    draw_box(ax, 8.8, 5.0, 2.8, 0.9, "Kick FSM\n9 状态", fc="#E3F2FD", ec="#1565C0")
    for x1, x2 in [(3.6, 4.0), (7.0, 7.2)]:
        arrow(ax, x1, 5.0, x2, 5.0)
    draw_box(ax, 3.5, 3.5, 3.5, 0.9, "KeyframeController\nsmoothstep 插值", fc="#FFF3E0", ec="#EF6C00")
    draw_box(ax, 7.5, 3.5, 3.0, 0.9, "PD 位置控制\nkp=75 kv=5", fc="#FFF3E0", ec="#EF6C00")
    draw_box(ax, 10.5, 3.5, 2.2, 0.9, "可选 Balance\n踝/髋反馈", fc="#FFF3E0", ec="#EF6C00")
    arrow(ax, 5.5, 4.55, 3.5, 3.95)
    arrow(ax, 5.5, 4.55, 7.5, 3.95)
    arrow(ax, 8.8, 4.55, 10.5, 3.95)
    draw_box(ax, 6.0, 2.0, 4.5, 0.9, "PPO 残差 RL（v1~v12 多轮迭代）", fc="#F3E5F5", ec="#7B1FA2")
    arrow(ax, 7.5, 3.05, 7.0, 2.45)
    issues = [
        "[×] 无 Mock 层 → 无法在抽象环境快速迭代",
        "[×] 无软件工程文档链（仅 DESIGN.md）",
        "[×] smoothstep 非 quintic → 相位速度不连续",
        "[×] 30/30 最终倾倒；踝力矩 ±20 N·m 不足",
        "[×] 球门 x=4 m，球最远 ~1.34 m → 进球 0",
        "[×] RL 最终成功率仅 ~27%，未超越规则基线",
    ]
    for i, line in enumerate(issues):
        ax.text(0.4, 1.55 - i * 0.22, line, fontsize=9, color="#C62828")
    draw_box(ax, 10.0, 1.0, 3.5, 0.7, "→ 重构为 E:/tt1", fc="#E8F5E9", ec="#2E7D32", fontsize=9)
    _annotate_source(fig, "E:/T1/README.md · docs/DESIGN.md")
    return save_fig("24_t1_v1_approach")


def fig_t1_v1_batch_eval() -> Path:
    """图25: E:/T1 规则基线 30 次批量评估."""
    rows = _t1_v1_eval_csv()
    summary = _t1_v1_eval_summary()
    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    fig.suptitle("图25  E:/T1 规则基线 30 次批量评估（20260708_043046）", fontsize=13, fontweight="bold")
    if not rows and not summary:
        for ax in axes.flat:
            ax.axis("off")
        fig.text(
            0.5,
            0.5,
            "E:/T1 实验数据不可用\n请运行: python scripts/sync_t1_v1_snapshot.py",
            ha="center",
            va="center",
            fontsize=12,
            color="#C62828",
        )
        return save_fig("25_t1_v1_batch_eval")
    ok = sum(1 for r in rows if str(r.get("success", "")).lower() == "true")
    fail = len(rows) - ok
    axes[0, 0].pie(
        [ok, fail],
        labels=[f"成功 {ok}", f"失败 {fail}"],
        autopct="%1.1f%%",
        colors=["#43A047", "#E53935"],
        startangle=90,
    )
    axes[0, 0].set_title(f"核心成功率 {ok}/{len(rows)} = {100*ok/len(rows):.1f}%")
    dists = [float(r["ball_distance"]) for r in rows]
    axes[0, 1].hist(dists, bins=10, color="#1565C0", edgecolor="white", alpha=0.85)
    axes[0, 1].axvline(0.5, color="#C62828", ls="--", label="min_ball_distance=0.5m")
    axes[0, 1].axvline(4.0, color="#FF9800", ls=":", label="球门线 x=4.0m（球最远~1.34m）")
    axes[0, 1].set_xlabel("球位移 (m)")
    axes[0, 1].set_ylabel("频次")
    axes[0, 1].legend(fontsize=7)
    axes[0, 1].grid(alpha=0.3)
    for r in rows:
        x = float(r.get("direction_error_deg", 0) or 0)
        y = float(r.get("ball_distance", 0) or 0)
        ok_t = str(r.get("success", "")).lower() == "true"
        axes[1, 0].scatter(x, y, c="#43A047" if ok_t else "#E53935", alpha=0.7, s=40)
    axes[1, 0].axvline(20, color="#757575", ls="--", label="方向容差 20°")
    axes[1, 0].axhline(0.5, color="#757575", ls="--", label="最小位移 0.5m")
    axes[1, 0].set_xlabel("方向误差 (°)")
    axes[1, 0].set_ylabel("球位移 (m)")
    axes[1, 0].legend(fontsize=7)
    axes[1, 0].grid(alpha=0.3)
    final_x = [float(r.get("final_ball_x", 0) or 0) for r in rows]
    fell = [str(r.get("robot_fell", "")).lower() == "true" for r in rows]
    colors = ["#E53935" if f else "#43A047" for f in fell]
    axes[1, 1].bar(range(len(final_x)), final_x, color=colors, alpha=0.85)
    axes[1, 1].axhline(4.0, color="#FF9800", ls="--", lw=2, label="球门线 x=4.0m")
    axes[1, 1].set_xlabel("Trial index")
    axes[1, 1].set_ylabel("最终球 x (m)")
    axes[1, 1].set_title(f"进球 0；跌倒 {summary.get('falls', 30)}/30")
    axes[1, 1].legend(fontsize=8)
    axes[1, 1].grid(axis="y", alpha=0.3)
    _annotate_source(fig, "outputs/t1_v1_first_attempt/eval_30/")
    plt.tight_layout()
    return save_fig("25_t1_v1_batch_eval")


def fig_t1_v1_failure_reasons() -> Path:
    """图26: E:/T1 8 次失败原因分解."""
    rows = _t1_v1_eval_csv()
    fig, ax = plt.subplots(figsize=(10, 5))
    fig.suptitle("图26  E:/T1 规则基线失败原因分解（8/30）", fontsize=13, fontweight="bold")
    counts: dict[str, int] = {}
    for r in rows:
        if str(r.get("success", "")).lower() == "true":
            continue
        reason = (r.get("failure_reason") or "unknown").strip()
        for part in reason.split(";"):
            part = part.strip()
            if not part:
                continue
            key = part.split("=")[0] if "=" in part else part
            counts[key] = counts.get(key, 0) + 1
    if counts:
        labels = list(counts.keys())
        vals = [counts[k] for k in labels]
        colors = ["#C62828", "#EF6C00", "#7B1FA2", "#546E7A"][: len(labels)]
        bars = ax.barh(labels, vals, color=colors)
        ax.bar_label(bars, fmt="%d")
        ax.set_xlabel("出现次数（单次 trial 可含多项）")
    ax.text(
        0.98,
        0.02,
        "根因：randomization 对球位/力度加噪 → 触球点偏移\n"
        "偶发 distance<0.5 或 dir_err>20° 甚至 180°（球几乎未动）",
        transform=ax.transAxes,
        ha="right",
        va="bottom",
        fontsize=9,
        bbox=dict(boxstyle="round", fc="#FFFDE7", ec="#F9A825", alpha=0.9),
    )
    _annotate_source(fig, "trials.csv failure_reason 列")
    plt.tight_layout()
    return save_fig("26_t1_v1_failure_reasons")


def fig_t1_v1_rl_evolution() -> Path:
    """图27: E:/T1 PPO 多版本 RL 评估演进."""
    rates = _t1_v1_rl_eval_rates()
    fig, ax1 = plt.subplots(figsize=(10, 5.5))
    fig.suptitle("图27  E:/T1 PPO 残差 RL 多版本 eval_final 成功率", fontsize=13, fontweight="bold")
    if not rates:
        ax1.text(0.5, 0.5, "无 RL metrics.json", ha="center", va="center")
        return save_fig("27_t1_v1_rl_evolution")
    vers = [r[0] for r in rates]
    succ = [r[1] for r in rates]
    fall = [r[2] for r in rates]
    x = np.arange(len(vers))
    bars = ax1.bar(x - 0.15, succ, 0.3, label="核心成功率 (%)", color="#1565C0")
    ax1.bar(x + 0.15, fall, 0.3, label="跌倒率 (%)", color="#E53935", alpha=0.85)
    ax1.bar_label(bars, fmt="%.0f", fontsize=7)
    ax1.set_xticks(x)
    ax1.set_xticklabels(vers)
    ax1.set_ylabel("百分比 (%)")
    ax1.set_ylim(0, 55)
    ax1.axhline(73.3, color="#43A047", ls="--", lw=1.5, label="规则基线 73.3%")
    ax1.legend(fontsize=8)
    ax1.grid(axis="y", alpha=0.3)
    best_i = int(np.argmax(succ))
    ax1.annotate(
        f"最高 v{vers[best_i]} = {succ[best_i]:.1f}%",
        xy=(best_i, succ[best_i]),
        xytext=(best_i, succ[best_i] + 8),
        ha="center",
        fontsize=9,
        arrowprops=dict(arrowstyle="->", color="#424242"),
    )
    _annotate_source(fig, "outputs/t1_v1_first_attempt/rl_metrics/")
    plt.tight_layout()
    return save_fig("27_t1_v1_rl_evolution")


def fig_t1_v1_vs_tt1() -> Path:
    """图28: 第一次尝试 vs 当前 tt1 项目关键指标对比."""
    v1 = _t1_v1_eval_summary()
    t1 = _load_json(ROOT / "outputs/t1_stable_batch_summary.json")
    field = _load_json(ROOT / "outputs/videos/field_batch/field_batch_summary.json")
    fig, ax = plt.subplots(figsize=(11, 6))
    fig.suptitle("图28  E:/T1（第一次） vs E:/tt1（当前）关键指标对比", fontsize=13, fontweight="bold")
    metrics = ["核心\n成功率", "穿门\n成功率", "零跌倒\n比例", "平均球距\n(m)", "进球数\n/30"]
    v1_vals = [
        100 * float(v1.get("rate", 0)),
        0.0,
        0.0,
        float(v1.get("ball_distance", {}).get("mean", 0)),
        float(v1.get("goals", 0)),
    ]
    tt1_vals = [
        100 * float(t1.get("contact_success_rate", 0)) if isinstance(t1, dict) else 0,
        100 * float(field.get("goal_rate", 0)) if isinstance(field, dict) else 0,
        100 * (1 - float(t1.get("robot_fell_count", 30)) / 30) if isinstance(t1, dict) else 0,
        float(t1.get("mean_ball_distance", 0)) if isinstance(t1, dict) else 0,
        float(field.get("goal_count", 0)) if isinstance(field, dict) else 0,
    ]
    x = np.arange(len(metrics))
    w = 0.35
    b1 = ax.bar(x - w / 2, v1_vals, w, label="E:/T1 第一次", color="#EF6C00", alpha=0.85)
    b2 = ax.bar(x + w / 2, tt1_vals, w, label="E:/tt1 当前", color="#43A047", alpha=0.85)
    ax.bar_label(b1, fmt="%.1f", fontsize=7)
    ax.bar_label(b2, fmt="%.1f", fontsize=7)
    ax.set_xticks(x)
    ax.set_xticklabels(metrics)
    ax.set_ylabel("数值（成功率/距离/进球数为绝对值）")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    ax.text(
        0.5,
        -0.18,
        "E:/T1：规则 73.3%、进球 0、30/30 倾倒 | E:/tt1：T1 stable 100%、field 30/30 穿门、0 跌倒",
        transform=ax.transAxes,
        ha="center",
        fontsize=9,
        color="#37474F",
    )
    _annotate_source(fig, "eval_30 summary vs t1_stable/field_batch")
    plt.tight_layout()
    return save_fig("28_t1_v1_vs_tt1")


def copy_existing_figures() -> dict[str, Path]:
    copied: dict[str, Path] = {}
    # video frames only — RL figures are regenerated from JSON
    videos = [
        ("11_demo_chip", ROOT / "outputs" / "videos" / "chip_batch" / "t1_chip_kick_01.mp4", 2.5),
        ("12_demo_field", ROOT / "outputs" / "videos" / "field_batch" / "t1_kick_field_01.mp4", 2.0),
        ("13_demo_t1", ROOT / "outputs" / "videos" / "t1_kick_demo.mp4", 2.0),
        ("21_demo_chip_contact", ROOT / "outputs" / "videos" / "chip_batch" / "t1_chip_kick_01.mp4", 1.85),
    ]
    for name, vpath, sec in videos:
        dst = FIG_DIR / f"{name}.png"
        if extract_video_frame(vpath, dst, sec):
            copied[name] = dst
    return copied


def set_doc_font(run, size=11, bold=False):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = "宋体"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")


def add_heading(doc: Document, text: str, level: int = 1):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.name = "黑体"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
    return h


def add_para(doc: Document, text: str, bold=False, size=11):
    p = doc.add_paragraph()
    run = p.add_run(text)
    set_doc_font(run, size=size, bold=bold)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.25
    return p


def add_image(doc: Document, path: Path, caption: str, width=Inches(5.8)):
    if path.exists():
        doc.add_picture(str(path), width=width)
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = cap.add_run(caption)
        set_doc_font(run, size=10)
        run.font.color.rgb = RGBColor(80, 80, 80)
    else:
        add_para(doc, f"[图片缺失: {caption}]")


def add_table(doc: Document, headers: list[str], rows: list[list[str]]):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = h
        for p in hdr[i].paragraphs:
            for run in p.runs:
                set_doc_font(run, bold=True, size=10)
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            cell = table.rows[ri + 1].cells[ci]
            cell.text = str(val)
            for p in cell.paragraphs:
                for run in p.runs:
                    set_doc_font(run, size=10)
    doc.add_paragraph()


def add_analysis(doc: Document, title: str, body: str) -> None:
    """Insert a titled analysis block after a figure."""
    add_para(doc, title, bold=True, size=10)
    add_para(doc, body, size=10)


def add_figure_with_analysis(
    doc: Document,
    path: Path,
    caption: str,
    analysis_title: str,
    analysis_body: str,
    *,
    width: float = 5.8,
) -> None:
    add_image(doc, path, caption, width=Inches(width))
    if analysis_body.strip():
        add_analysis(doc, analysis_title, analysis_body)


def build_document(figures: dict[str, Path]) -> None:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.8)
    section.right_margin = Cm(2.8)

    # Cover
    for _ in range(4):
        doc.add_paragraph()
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = title.add_run("Booster T1 仿人踢球动作控制系统\n课程设计报告（图文版 v4.0）")
    r.font.size = Pt(22)
    r.font.bold = True
    r.font.name = "黑体"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for line in [
        "课程题目：题目三 — Booster T1 仿人踢球动作控制系统",
        f"报告日期：{date.today().isoformat()}",
        "项目路径：E:\\tt1",
    ]:
        sr = sub.add_run(line + "\n")
        set_doc_font(sr, size=12)
    doc.add_page_break()

    add_heading(doc, "摘要", 1)
    add_para(
        doc,
        "本项目基于 Booster T1 人形机器人与 MuJoCo/Mock 足球仿真环境，实现了可验收、可扩展、可批量复现的仿人踢球控制系统。"
        "主方案为 FSM + 关键帧 + 五次多项式轨迹 + PD 控制 + 躯干姿态反馈；T1 路径含触球门控、连续 quintic 收腿与动作真实感优化。"
        "P0 验收通过 109+ 项自动化测试；T1 stable 30 trials 四项成功率 100%、零跌倒；field 30/30 穿门进球；chip 3/3 过门高度约 1.55–1.62 m。"
        "本报告 v4.0 按课程设计 11 章目录重组；Word 版含 28 张实时生成配图，每张图附可视化分析段落。",
    )

    add_heading(doc, "1 项目名称", 1)
    add_para(doc, "Booster T1 仿人踢球动作控制系统（Booster T1 Humanoid Soccer Kick Control System）")
    add_table(
        doc,
        ["项", "内容"],
        [
            ["课程题目", "题目三 — Booster T1 仿人踢球动作控制系统"],
            ["开发周期", "2026-06 — 2026-07（阶段 0–16）"],
            ["技术栈", "Python 3.10 · MuJoCo · Mock · FSM · Quintic · pytest"],
        ],
    )

    add_heading(doc, "2 项目背景与意义", 1)
    add_para(doc, "2.1 项目背景", bold=True)
    add_para(
        doc,
        "仿人机器人足球是 RoboCup 与人形竞赛的核心场景。Booster T1 在固定球位下完成平踢，"
        "使足球朝目标球门运动并保证踢后稳定，是机器人软件工程课程综合题目。"
        "本项目采用 Mock 优先、MuJoCo 可替换策略，在 WSL 上完成 T1 模型与 M-Field 球场演示。",
    )
    add_para(doc, "2.2 项目意义", bold=True)
    add_table(
        doc,
        ["维度", "意义"],
        [
            ["工程", "SRS→架构→实现→测试→验收完整链路"],
            ["控制", "可解释 FSM+轨迹+PD，便于调试与答辩"],
            ["扩展", "四类接口预留 ROS2/SDK/RL"],
            ["教学", "E:/T1 失败与 E:/tt1 成功对比体现迭代价值"],
        ],
    )
    add_para(doc, "2.3 开发阶段时间线", bold=True)
    add_table(
        doc,
        ["时间", "里程碑", "证据"],
        [
            ["阶段 0–1", "SRS、架构、接口、测试/验收计划", "docs/*_specification.md, *_plan.md"],
            ["阶段 2–14", "Mock/MuJoCo/FSM/评估/批量", "README、project3_kick_control/"],
            ["2026-07-09", "P0 验收 109 passed", "docs/acceptance_report.md"],
            ["2026-07-09", "T1 stable 调参 + 30 batch", "t1_stability_tuning_report.md"],
            ["阶段 16", "RL、chip、field、穿门判定", "rl_*, chip_*, conversation_summary.md"],
            ["2026-07-14", "chip 过门优化、报告 v4.0", "outputs/videos/chip_batch/"],
        ],
    )

    add_heading(doc, "3 需求分析", 1)
    add_para(doc, "3.1 用户角色", bold=True)
    add_table(
        doc,
        ["角色", "描述", "主要诉求"],
        [
            ["开发者", "编写/调试控制与仿真", "Mock 快速迭代、可复现 batch"],
            ["测试员", "运行 pytest 与验收", "一键验收、失败可追溯"],
            ["演示者", "答辩现场展示", "Live Viewer、MP4、PPT"],
            ["评审者", "导师/助教验收", "P0 达标、文档齐全"],
        ],
    )
    add_para(doc, "3.2 功能需求", bold=True)
    add_table(
        doc,
        ["优先级", "需求项", "状态"],
        [
            ["P0", "固定球位平踢、30 次统计、不崩溃", "✅"],
            ["P0", "FSM 六阶段、STOP/RESET、实验记录", "✅"],
            ["P1", "批量扰动、视频叠加、平衡开关", "✅"],
            ["P2", "高进球、chip 挑射、RL 曲线", "部分 ✅"],
            ["P2", "ROS2、模仿学习", "❌ 接口预留"],
        ],
    )
    add_para(doc, "3.3 非功能需求", bold=True)
    add_table(
        doc,
        ["类别", "要求", "实现"],
        [
            ["可测试性", "Mock 不依赖 MuJoCo", "144 pytest"],
            ["可维护性", "control 不 import MuJoCo", "adapter 模式"],
            ["可靠性", "单次失败不中断批量", "batch_runner"],
            ["可追溯性", "failure_stage/reason", "EvaluationLog"],
        ],
    )
    add_para(doc, "3.4 验收标准", bold=True)
    add_table(
        doc,
        ["验收项", "要求", "状态"],
        [
            ["P0 一键验收", "109 passed", "✅ 2026-07-09"],
            ["固定球位平踢", "球朝球门运动", "✅"],
            ["30 次统计", "成功率汇总", "✅"],
            ["动作六阶段", "准备→恢复完整", "✅"],
            ["软件工程交付", "设计+测试+失败分析", "✅"],
        ],
    )

    add_heading(doc, "4 系统总体设计", 1)
    add_para(
        doc,
        "系统以 TaskCommand、WorldState、RobotAction、EvaluationLog 四类公共接口解耦控制器与环境。"
        "采用 Mock 优先、环境可替换策略：control 层不直接依赖 MuJoCo，仅 mujoco_env.py 加载物理引擎。",
    )
    add_figure_with_analysis(
        doc,
        figures["01_system_architecture"],
        "图1 系统总体架构",
        "【图1 分析】",
        "数据自 TaskCommand 进入 KickStateMachine，经控制器生成 RobotAction，环境返回 WorldState 后由 Evaluator 输出 EvaluationLog。"
        "该分层使 Mock 与 MuJoCo/T1 可互换，批量实验、CSV/JSON/视频输出共用同一评估契约；"
        "单次 trial 失败仅写入 failure_stage/reason，不中断后续 seed。",
    )

    add_para(doc, "4.2 模块划分", bold=True)
    add_table(
        doc,
        ["模块", "路径", "职责"],
        [
            ["公共接口", "common/", "四类公共数据结构"],
            ["控制层", "control/", "FSM、轨迹、PD、T1 踢球"],
            ["环境层", "environment/", "Mock/MuJoCo/T1 场景"],
            ["评估层", "evaluation/", "metrics、批量、视频"],
            ["挑战", "rl/", "残差 PPO（Mock）"],
        ],
    )

    add_heading(doc, "5 详细设计", 1)
    add_figure_with_analysis(
        doc,
        figures["02_control_flow"],
        "图2 控制流程图（含评估、可视化、失误记录与批量实验）",
        "【图2 分析】",
        "左侧平滑回路表示 FSM 未终止时持续「读状态→规划→执行→安全检查」，避免示意图中直线折返的误解。"
        "右侧红色失误分支强调：跌倒、超时、NaN 等仍产出 EvaluationLog 并计入 failure_breakdown。"
        "底部四路输出（CSV、JSON/MD、统计图、MP4）与批量循环框体现软件工程可验收性。",
        width=6.2,
    )

    add_para(doc, "5.1 状态机设计", bold=True)
    add_figure_with_analysis(
        doc,
        figures["03_state_machine"],
        "图3 踢球动作状态图（FSM，12 状态）",
        "【图3 分析】",
        "作业要求的六段动作（准备/支撑/摆腿/触球/收腿/恢复）映射为 PREPARE→…→STABLE。"
        "任意活动态可因 state_timeout 进入 FAILED，或 STOP 进入 STOPPED；RESET 返回 IDLE。"
        "T1 chip 模式复用同一 FSM，差异由 t1_kick_targets 与触球冲量参数驱动。",
    )

    add_para(doc, "5.2 算法流程", bold=True)
    add_figure_with_analysis(
        doc,
        figures["04_algorithm_pipeline"],
        "图4 控制算法链路",
        "【图4 分析】",
        "T1 路径：build_phase_targets 生成相位目标 → QuinticTrajectoryPlanner 插值（t1_phase_continuous 保证相位速度连续）"
        "→ BalanceController 叠加支撑腿修正 → 触球后 begin_post_contact_retract 专用 quintic 收腿。"
        "MuJoCo 侧配合 t1_kinematic_blend 软跟踪、触球阶段门控与可选锁球，在演示稳定性与动作连贯性间折中。",
    )
    add_para(doc, "5.3 关键公式", bold=True)
    add_para(doc, "• 五次多项式轨迹：满足起止位置/速度边界，阶段内平滑插值关节角 q(t) 与 dq(t)。")
    add_para(doc, "• PD 控制：τ = Kp(q_desired − q) + Kd(dq_desired − dq)，输出经力矩限幅。")
    add_para(doc, "• 平衡反馈：根据躯干 roll/pitch 输出髋/踝/躯干修正量，修正量有上限，不覆盖踢球主轨迹。")
    add_para(doc, "• MuJoCo 触球门控：仅在 FORWARD_SWING/CONTACT 阶段且踢球脚与球碰撞时施加冲量；触球前可锁球防止误触。")
    add_para(doc, "5.4 公共接口与评估指标", bold=True)
    add_table(
        doc,
        ["指标", "说明", "成功判定"],
        [
            ["direction_error_deg", "球速方向与目标方向夹角", "≤ direction_tolerance_deg"],
            ["ball_distance", "球水平位移", "≥ minimum_ball_distance"],
            ["maximum_ball_speed", "触球后最大球速", "≥ minimum_contact_speed"],
            ["goal_success", "穿过球门线且在门框内", "ball_crossed_goal_mouth"],
            ["stability_success", "未跌倒且恢复稳定", "连续 stable_duration 满足阈值"],
        ],
    )

    add_heading(doc, "6 系统实现", 1)
    add_para(doc, "6.1 开发环境", bold=True)
    add_table(
        doc,
        ["环境", "用途"],
        [
            ["Windows 10/11", "VS Code、查看 outputs、生成 Word/PPT"],
            ["Ubuntu WSL", "pytest、MuJoCo、批量实验"],
            ["Python 3.10+", "虚拟环境 .venv"],
        ],
    )
    add_para(doc, "6.2 关键代码说明", bold=True)
    add_para(doc, "• 触球门控（mujoco_env.py）：阶段+脚部位门控，触球前锁球防误触。")
    add_para(doc, "• 连续收腿（t1_kick_controller.py）：begin_post_contact_retract() 消除 env 双路 blend 抽帧。")
    add_para(doc, "• 穿门判定（metrics.py）：ball_crossed_goal_mouth()，触球成功≠穿门成功。")
    add_para(doc, "6.3 配置与参数", bold=True)
    add_table(
        doc,
        ["参数", "位置", "含义", "推荐值/范围"],
        [
            ["kick.direction_deg", "kick", "踢球方向（度）", "0 = 朝球门中心"],
            ["kick.strength", "kick", "踢球力度", "[0.0, 1.0]，stable=0.68"],
            ["kick.leg", "kick", "踢球腿", "left / right"],
            ["ball.initial_position", "ball", "固定球位 [x,y,z]", "米"],
            ["timing.*", "timing", "各 FSM 阶段持续时间", "秒，见 YAML"],
            ["balance.roll_kp", "balance", "Roll 反馈增益", "stable=0.70"],
            ["evaluation.direction_tolerance_deg", "evaluation", "方向容差", "20°"],
            ["kick.chip.target_loft_deg", "kick.chip", "挑射仰角", "chip 模式专用"],
        ],
    )

    add_para(doc, "6.4 运行方法", bold=True)
    add_table(
        doc,
        ["用途", "命令", "说明"],
        [
            ["一键验收", "bash scripts/run_acceptance.sh", "pytest + Mock/MuJoCo 批量"],
            ["单元测试", "pytest tests/unit -v", "87+ 用例"],
            ["集成测试", "pytest tests/integration -v", "22+ 用例"],
            ["Mock 30 次", "python tests/run_30_trials.py --env mock --trials 30", "批量 CSV/报告"],
            ["T1 30 次", "python scripts/run_t1_stable_batch.py --trials 30", "稳定配置验证"],
            ["球场视频", "python scripts/run_t1_field_video_batch.py --count 30", "12 档站位"],
            ["高踢视频", "python scripts/run_t1_chip_video_batch.py --count 3", "挑射演示"],
            ["RL 训练", "bash scripts/run_rl_train.sh", "残差 PPO（Mock）"],
        ],
    )
    add_para(doc, "测试原则：Mock 测试不依赖 MuJoCo；MuJoCo 模型缺失时记录失败但不崩溃；相同 seed 可复现实验。")

    add_heading(doc, "7 系统测试", 1)
    add_para(doc, "7.1 测试计划与用例", bold=True)
    add_table(
        doc,
        ["类型", "命令", "规模"],
        [
            ["单元测试", "pytest tests/unit -v", "87+ 用例"],
            ["集成测试", "pytest tests/integration -v", "22+ 用例"],
            ["全量 pytest", "pytest tests/unit tests/integration", "144 collected"],
            ["一键验收", "bash scripts/run_acceptance.sh", "P0 全套"],
            ["T1 batch", "python scripts/run_t1_stable_batch.py --trials 30", "30 seed"],
        ],
    )
    add_para(doc, "7.2 测试结果", bold=True)
    add_para(doc, "P0 验收（2026-07-09）：109 passed in 36.19s。T1 stable 30/30 零跌倒；Field 30/30 穿门；Chip 3/3。")
    add_figure_with_analysis(
        doc,
        figures["08_failure_fix"],
        "图8 稳定性调参变体对比 + RECOVER 跌倒修复说明",
        "【图8 分析】",
        "五组 stability 变体对比显示：过短 retract/recover 或过高 strength 会在 RECOVER 阶段触发 robot_fell。"
        "最终 t1_kick_stable.yaml 实现 30/30 零跌倒。",
        width=6.0,
    )
    if "16_failure_breakdown" in figures:
        add_figure_with_analysis(
            doc,
            figures["16_failure_breakdown"],
            "图16 全项目 failure_breakdown 失误统计",
            "【图16 分析】",
            "汇总各 batch 的 failure_reason 频次；经 goal tuning 与 stable 调参后，主路径失败计数接近零。",
            width=6.0,
        )
    if "17_mock_failure_scatter" in figures:
        add_figure_with_analysis(
            doc,
            figures["17_mock_failure_scatter"],
            "图17 困难 Mock 试验失误散点",
            "【图17 分析】",
            "short_of_goal_line 集群在 x≈2.97 m 处，与图22 strength 调参叙事一致。",
            width=5.8,
        )
    add_para(doc, "7.3 异常处理", bold=True)
    add_table(
        doc,
        ["类别", "原因码", "处理策略"],
        [
            ["Mock", "mock_contact_probability_miss", "测试设 success_probability=1.0"],
            ["Mock", "state_timeout", "进入 FAILED，记录 failure_stage"],
            ["MuJoCo", "mujoco_model_missing", "输出日志，不崩溃"],
            ["T1", "robot_fell @ RECOVER", "已修复：t1_kick_stable.yaml"],
            ["chip", "误触球", "触球阶段门控 + 触球前锁球"],
        ],
    )
    add_para(doc, "批量规则：单次失败不终止后续 trial；所有失败均记录 failure_stage 与 failure_reason。")

    add_heading(doc, "8 项目管理", 1)
    add_para(doc, "8.1 小组分工", bold=True)
    add_table(
        doc,
        ["模块", "任务", "提交成果"],
        [
            ["需求与设计", "SRS、架构、详细设计、接口", "docs/*_specification.md"],
            ["控制算法", "FSM、Quintic、T1/chip", "project3_kick_control/control/"],
            ["仿真环境", "Mock/MuJoCo、球场", "environment/, models/field/"],
            ["评估实验", "批量、metrics、视频", "outputs/, scripts/run_*"],
            ["答辩交付", "PPT、Word、手册", "docs/*.pptx, *.docx"],
        ],
    )
    add_para(doc, "8.2 进度计划", bold=True)
    add_table(
        doc,
        ["阶段", "内容", "完成"],
        [
            ["0–1", "需求与设计文档", "✅ 2026-06"],
            ["2–14", "核心实现", "✅ 2026-06~07"],
            ["15", "P0 验收", "✅ 2026-07-09"],
            ["16", "chip/field/RL", "✅ 2026-07-14"],
            ["交付", "报告/PPT v4.0", "✅ 2026-07-15"],
        ],
    )
    add_para(doc, "8.3 会议记录", bold=True)
    add_table(
        doc,
        ["日期", "议题", "结论"],
        [
            ["2026-07-09", "P0 验收", "109 passed"],
            ["2026-07-09~14", "chip 七轮反馈", "cross_z 1.55–1.62 m"],
            ["2026-07-14", "答辩材料合并", "唯一 PPT 149 页"],
            ["2026-07-15", "报告 11 章重组", "本报告 v4.0"],
        ],
    )
    add_para(doc, "8.4 版本管理", bold=True)
    add_para(doc, "Git 管理项目；main 为可验收主线；E:/T1 快照见 outputs/t1_v1_first_attempt/。")

    add_heading(doc, "9 成果展示", 1)
    add_para(doc, "以下图表由 scripts/generate_project_report_docx.py 从 outputs/ 最新 JSON/CSV/MP4 实时生成。", size=10)

    t1_sum = _load_json(ROOT / "outputs/t1_stable_batch_summary.json")
    field_sum = _load_json(ROOT / "outputs/videos/field_batch/field_batch_summary.json")
    chip_data = _load_json(ROOT / "outputs/videos/chip_batch/chip_batch_summary.json")
    chip_items = chip_data if isinstance(chip_data, list) else []

    add_para(doc, "9.1 实验数据与量化指标", bold=True)
    add_figure_with_analysis(
        doc,
        figures["05_experiment_success_rates"],
        "图5 四环境成功率对比（JSON 实时读取）",
        "【图5 分析】",
        "Mock baseline 与 T1 stable 四项指标均为 100%，说明规则控制在抽象与真实模型上均已收敛。"
        "Field 模式 goal_success 100% 而 contact 略低，反映穿门判定比单纯触球更严格。"
        "困难 Mock（goal_tuning）goal_success 约 97% 是路线 B 调参前的对照基线，用于说明 strength 对门线距离的影响。",
        width=6.0,
    )
    add_figure_with_analysis(
        doc,
        figures["06_t1_metrics"],
        "图6 T1 稳定配置：30 trials 方向误差散点 + 球距直方图",
        "【图6 分析】",
        "方向误差集中在 ±5° 以内，球距分布单峰且远离 minimum_ball_distance 阈值，说明 t1_kick_stable.yaml 在重复性上可靠。"
        "零跌倒与散点无离群值共同支撑「可批量验收」结论；若出现离群 seed 应查 failure_stage 而非改全局参数。",
        width=6.0,
    )
    if isinstance(t1_sum, dict):
        add_table(
            doc,
            ["指标", "结果（t1_stable_batch_summary.json）"],
            [
                ["contact_success_rate", f"{100*float(t1_sum.get('contact_success_rate', 0)):.0f}%"],
                ["robot_fell_count", f"{t1_sum.get('robot_fell_count', 0)} / 30"],
                ["mean_ball_distance", f"{float(t1_sum.get('mean_ball_distance', 0)):.3f} m"],
                ["mean_direction_error", f"{float(t1_sum.get('mean_direction_error_deg', 0)):.2f}°"],
            ],
        )

    add_para(doc, "9.2 统计图表", bold=True)
    if "14_field_role_analysis" in figures:
        add_figure_with_analysis(
            doc,
            figures["14_field_role_analysis"],
            "图14 各战术站位进球率与平均球速",
            "【图14 分析】",
            "12 档 preset 覆盖边路与中路、远近距；进球率柱状图应全部为 100%，球速差异反映站位对摆腿空间的影响。"
            "face_goal + kick_aim 保证无论 spawn 侧向偏移，踢球方向仍对准球门中心，是 field 模式可复现的关键。",
            width=6.0,
        )
    if isinstance(field_sum, dict):
        add_table(
            doc,
            ["指标", "结果（field_batch_summary.json）"],
            [
                ["trials", str(field_sum.get("trials", 30))],
                ["goal_count / goal_rate", f"{field_sum.get('goal_count', 0)} / {100*float(field_sum.get('goal_rate', 0)):.0f}%"],
                ["fall_count", str(field_sum.get("fall_count", 0))],
            ],
        )

    add_para(doc, "9.3 高踢/挑射（chip）", bold=True)
    add_figure_with_analysis(
        doc,
        figures["07_chip_metrics"],
        "图7 高踢指标：峰高、过门高度 cross_z、球速（JSON 实时读取）",
        "【图7 分析】",
        "ball_peak_height 接近 1.8 m 横梁说明 loft 与 post_contact_z_boost 充足；"
        "goal_crossing_height（cross_z）比峰高更能反映「进门观感」——球在门线处仍应有足够高度越过门将。"
        "三档侧向 preset + face_goal 使踢球方向始终对准球门中心；chip_success 3/3 表明参数已锁定。",
        width=6.5,
    )
    if chip_items:
        c0 = chip_items[0]
        cross = c0.get("goal_crossing_height")
        add_table(
            doc,
            ["指标", "结果（chip-01 示例）"],
            [
                ["ball_peak_height", f"{float(c0.get('ball_peak_height', 0)):.2f} m"],
                ["goal_crossing_height", f"{float(cross):.2f} m" if cross else "n/a"],
                ["maximum_ball_z_speed", f"{float(c0.get('maximum_ball_z_speed', 0)):.2f} m/s"],
                ["chip_success", str(c0.get("chip_success", True))],
            ],
        )
    if "19_chip_tuning_evolution" in figures:
        add_figure_with_analysis(
            doc,
            figures["19_chip_tuning_evolution"],
            "图19 chip 调参演进（A3 前 1.35 m → 最终过门 ~1.58 m）",
            "【图19 分析】",
            "七轮用户反馈驱动参数迭代：早期过门仅 ~1.35 m 易被横梁或门将拦截；"
            "逐步提高 target_loft_deg、impulse_scale、post_contact_z_boost 并前移 spawn 后，cross_z 稳定在 1.55–1.62 m。"
            "horizontal_impulse_scale 下调避免脚刮球压平弹道，是 chip 与平射参数解耦的典型权衡。",
            width=6.0,
        )
    if "20_motion_realism_pipeline" in figures:
        add_figure_with_analysis(
            doc,
            figures["20_motion_realism_pipeline"],
            "图20 动作真实感改进：触球 snap、双路收腿、kinematic 硬覆盖等问题与解法",
            "【图20 分析】",
            "左侧问题链：触球后 env 层 0.16 s blend 与 FSM RETRACT 双路控制导致收腿「抽帧」；"
            "kinematic 硬覆盖使关节角瞬变。右侧解法：去掉 env snap，由 T1KickController.begin_post_contact_retract()"
            "驱动 0.52 s quintic 收腿 + 0.75 s 恢复；t1_phase_continuous 保证相位速度连续，观感接近真实踢球。",
            width=6.2,
        )

    add_para(doc, "9.4 球轨迹与跨环境对比", bold=True)
    if "15_ball_trajectory" in figures:
        add_figure_with_analysis(
            doc,
            figures["15_ball_trajectory"],
            "图15 成功案例球 x 轨迹与触球时刻（baseline_repro.json）",
            "【图15 分析】",
            "球 x 坐标在触球时刻出现斜率突变，之后近似匀速直至穿门线 x=3.0 m。"
            "该曲线用于验证 contact 检测与 maximum_ball_speed 采样窗口对齐；若触球前 x 已移动，应排查锁球或误触。",
            width=5.8,
        )
    if "18_env_metrics_compare" in figures:
        add_figure_with_analysis(
            doc,
            figures["18_env_metrics_compare"],
            "图18 T1 / Field / Mock 核心指标对比",
            "【图18 分析】",
            "三环境并列对比 direction_error、ball_distance、goal_success 等，T1 与 field 在穿门指标上对齐，"
            "Mock 在困难配置下 goal_success 略低，说明物理参数（strength、摩擦）需在抽象层单独标定。"
            "跨环境一致性是「Mock 优先、MuJoCo 验证」策略是否成功的直观证据。",
            width=5.8,
        )

    if "22_goal_tuning" in figures:
        add_figure_with_analysis(
            doc,
            figures["22_goal_tuning"],
            "图22 路线 B：困难 Mock goal_success 调参（goal_tuning_comparison.json）",
            "【图22 分析】",
            "strength=0.75 时 mean_final_ball_x≈2.97 m，门线 x=3.0，17/30 为 short_of_goal_line。"
            "提至 0.90 后 goal_success 96.7%；该图说明「触球成功 ≠ 穿门成功」，评估链必须包含 ball_crossed_goal_mouth。"
            "详见 docs/goal_tuning_report.md。",
            width=6.0,
        )

    add_para(doc, "9.5 演示截图（MP4 抽帧）", bold=True)
    demo_specs = [
        ("11_demo_chip", "图11 高踢/挑射演示（chip_batch，t≈2.5 s）",
         "【图11 分析】", "侧视帧可见球已越过门线且轨迹上飘；踢球腿处于收腿中后期，与 quintic 收腿时序一致。"),
        ("21_demo_chip_contact", "图21 挑射触球前后侧视分屏（t≈1.85 s）",
         "【图21 分析】", "左帧触球瞬间脚背与球接触，右帧触球后球已离地上升；分屏用于检查误触与触球冲量方向。"),
        ("12_demo_field", "图12 球场平射演示（field_batch）",
         "【图12 分析】", "M-Field 球场全景，机器人与球位 preset 可见；平射弹道低平，适合验证穿门判定与 face_goal 瞄准。"),
        ("13_demo_t1", "图13 T1 平踢演示",
         "【图13 分析】", "stable 配置下 T1 完成标准平踢；用于与 chip 侧视对比，展示同一 FSM 不同 YAML 参数的动作差异。"),
    ]
    for key, cap, atitle, abody in demo_specs:
        if key in figures:
            add_figure_with_analysis(doc, figures[key], cap, atitle, abody, width=5.5)

    if "23_docs_outputs_index" in figures:
        add_figure_with_analysis(
            doc,
            figures["23_docs_outputs_index"],
            "图23 全项目文档与实验输出索引（docs/18 + outputs/62+）",
            "【图23 分析】",
            "左列 docs/ 18 个 Markdown 覆盖需求→设计→测试→验收→专题报告；右列 outputs/ 按 CSV、JSON、视频、RL 分类。"
            "本 Word 报告与 project_report.md v4.0 均由此索引追溯原始证据。",
            width=6.2,
        )

    add_para(doc, "9.6 答辩材料", bold=True)
    add_table(
        doc,
        ["材料", "路径", "用途"],
        [
            ["答辩 PPT（唯一）", "docs/Booster_T1_答辩_PPT.pptx", "现场答辩，83 段内嵌视频"],
            ["Word 报告", "docs/Booster_T1_踢球控制系统_完整项目报告.docx", "书面提交"],
            ["深度学习手册", "docs/答辩深度学习手册.md", "导师问答"],
            ["实验视频源", "outputs/videos/", "MP4 原始文件"],
        ],
    )

    add_heading(doc, "10 问题分析与改进方向", 1)
    add_para(doc, "10.1 开发过程问题", bold=True)
    add_table(
        doc,
        ["阶段", "问题", "解决方法"],
        [
            ["P0", "MuJoCo 模型缺失崩溃", "adapter 异常捕获仍输出 EvaluationLog"],
            ["T1 stable", "RECOVER 跌倒", "strength↓、延长 recover、增强 balance → 0/30"],
            ["chip", "误触球/过门低/收腿抽帧", "门控+锁球+quintic 单路收腿"],
            ["球场", "球碰撞/视频过短", "单球体、video_followthrough"],
        ],
    )
    add_para(doc, "10.2 球场集成八大难点", bold=True)
    add_table(
        doc,
        ["#", "难点", "解法要点"],
        [
            ["1", "WSL 与 Windows 路径混用", "统一 /mnt/e/tt1；脚本内 ROOT 解析"],
            ["2", "MuJoCo 模型与 T1 XML 版本", "adapter 校验路径；缺失时 graceful fail"],
            ["3", "球门/球场坐标与穿门判定", "metrics.ball_crossed_goal_mouth + cross_z"],
            ["4", "多 preset 站位与 face_goal", "field_scene + kick_aim 自动对准"],
            ["5", "Live Viewer 与 headless 批量", "分离 run_live 与 batch 脚本"],
            ["6", "视频编码与帧率", "ffmpeg/OpenCV 统一 30 fps MP4"],
            ["7", "chip 与 stable 参数冲突", "独立 t1_chip_kick.yaml"],
            ["8", "收腿双路控制抽帧", "begin_post_contact_retract 单一路径"],
        ],
    )
    add_para(doc, "10.3 Chip 七轮用户反馈", bold=True)
    add_table(
        doc,
        ["轮次", "现象", "调整"],
        [
            ["1–2", "误触、球不飞", "触球门控 + 锁球；提高 strength/loft"],
            ["3", "过门高度偏低 (~1.35 m)", "A3：z_boost、spawn 前移"],
            ["4–5", "脚刮球、弹道平", "horizontal_impulse_scale↓"],
            ["6", "动作僵硬、收腿跳变", "quintic 相位连续 + 去 env blend"],
            ["7", "过门观感验收", "cross_z 1.55–1.62 m，3/3 success"],
        ],
    )
    add_para(doc, "10.4 挑战功能与 RL", bold=True)
    add_table(
        doc,
        ["挑战项", "状态", "说明"],
        [
            ["平踢高进球率", "已完成", "T1 stable 与 field 均为 100%"],
            ["高踢/挑射", "已完成", "t1_chip_kick.yaml，3 段双视角视频"],
            ["踢后平衡", "已完成", "balance 控制器 + stable 调参，0/30 跌倒"],
            ["强化学习", "部分完成", "Mock 残差 PPO + 训练曲线；未超越规则基线"],
            ["模仿学习/ROS2", "未实现", "架构已预留扩展接口"],
        ],
    )
    if "09_rl_training_curve" in figures:
        add_figure_with_analysis(
            doc,
            figures["09_rl_training_curve"],
            "图9 残差 PPO 训练曲线（由 training_rewards.json 重新生成；"
            "左：困难 Mock 64 rollouts；右：简单 Mock 回报饱和说明）",
            "【图9 分析】",
            "左 panel：outputs/rl_hard/ 64 rollouts 回报在 755~880 波动，反映困难 Mock 下策略仍在探索。"
            "右 panel：旧版 outputs/rl/ 简单 Mock 13 rollouts 恒为 874.22，matplotlib 绘出水平直线并非脚本 bug，而是奖励饱和。"
            "报告改用 rl_hard 数据重绘，避免误导读者以为 RL 未训练。",
            width=6.2,
        )
    if "10_rl_eval_compare" in figures:
        add_figure_with_analysis(
            doc,
            figures["10_rl_eval_compare"],
            "图10 残差 PPO vs 规则基线四维对比（成功率/回报分布/方向误差/文字结论）",
            "【图10 分析】",
            "四维对比显示残差 PPO 在困难 Mock 上未稳定超越规则基线（goal_success、direction_error 等）。"
            "结论与 docs/rl_comparison_report.md 一致：当前 reward 与 curriculum 不足以替代手工调参的 FSM+quintic 方案。"
            "RL 作为 P2 挑战项标记为「部分完成」，架构已预留 residual action 接口。",
            width=6.2,
        )

    add_para(doc, "10.5 E:/T1 第一次尝试复盘", bold=True)
    add_para(
        doc,
        "E:/T1 为本项目第一次独立尝试（2026-07-08 前后），采用 Python + MuJoCo 直接驱动 Booster T1，"
        "含规则基线（smoothstep 关键帧 + PD）与 PPO 残差 RL（v1~v12 共 12 轮迭代）。"
        "该路径在最低「球朝前滚、30 次统计、不崩溃」层面部分达标，但在穿门、踢后平衡、RL 超越基线与软件工程交付上均未成功，"
        "遂整体重构为当前 E:/tt1。以下基于 E:/T1/README.md、docs/DESIGN.md 与 outputs/ 实验数据复盘。",
    )
    add_para(doc, "10.5.1 技术路线对比", bold=True)
    add_table(
        doc,
        ["维度", "E:/T1 第一次", "E:/tt1 当前"],
        [
            ["项目结构", "单仓库 src/ 直连 MuJoCo", "Mock 优先 + 四类公共接口"],
            ["轨迹插值", "smoothstep 关键帧", "Quintic + 相位速度连续"],
            ["收腿控制", "FSM RETRACT 单路", "begin_post_contact_retract 专用 quintic"],
            ["软件文档", "DESIGN.md 1 份", "docs/ 18 份 + 追踪矩阵"],
            ["测试规模", "pytest 21 项", "pytest 144 项 + 一键验收"],
            ["穿门判定", "goal x=4 m，球最远 ~1.34 m", "field/chip 穿门 + cross_z"],
            ["RL 策略", "PPO 残差 v1~v12", "Mock 残差 PPO（未超基线）"],
        ],
    )
    add_figure_with_analysis(
        doc,
        figures["24_t1_v1_approach"],
        "图24 E:/T1 第一次尝试技术路线与主要局限",
        "【图24 分析】",
        "数据流为 YAML → MuJoCoSoccerEnv → FSM → KeyframeController(smoothstep) → PD，可选 Balance 与 PPO 残差并行。"
        "缺少 Mock 抽象层导致每次调参都需完整 MuJoCo 仿真；smoothstep 仅保证位置连续而非相位速度连续。"
        "图中红色条目概括了导致项目放弃并重构的五类硬性问题。",
        width=6.2,
    )
    add_para(doc, "10.5.2 规则基线 30 次批量评估", bold=True)
    v1_sum = _t1_v1_eval_summary()
    if v1_sum:
        add_table(
            doc,
            ["指标", "E:/T1 eval_30（20260708_043046）"],
            [
                ["核心成功率", f"{v1_sum.get('success', 0)}/30 = {100*float(v1_sum.get('rate', 0)):.1f}%"],
                ["崩溃", f"{v1_sum.get('crashes', 0)}"],
                ["进球", f"{v1_sum.get('goals', 0)}/30"],
                ["跌倒（robot_fell）", f"{v1_sum.get('falls', 30)}/30"],
                ["平均球距", f"{float(v1_sum.get('ball_distance', {}).get('mean', 0)):.2f} m"],
                ["最大球距", f"{float(v1_sum.get('ball_distance', {}).get('max', 0)):.2f} m"],
                ["平均方向误差", f"{float(v1_sum.get('direction_error_deg', {}).get('mean', 0)):.1f}°"],
            ],
        )
    add_figure_with_analysis(
        doc,
        figures["25_t1_v1_batch_eval"],
        "图25 E:/T1 规则基线 30 次批量评估四象限",
        "【图25 分析】",
        "左上：核心成功率 73.3%（22/30），满足最低「有统计」要求但未达挑战项。"
        "右上：球位移集中在 0.8~1.3 m，远低于球门线 x=4.0 m，解释进球数为 0。"
        "左下：8 次失败多落在方向误差>20° 或位移<0.5 m 区域，与 randomization 触球点偏移一致。"
        "右下：30/30 trial 最终 robot_fell=True，说明踢后平衡挑战完全未达成。",
        width=6.2,
    )
    add_figure_with_analysis(
        doc,
        figures["26_t1_v1_failure_reasons"],
        "图26 E:/T1 8 次失败原因分解",
        "【图26 分析】",
        "失败 trial 的 failure_reason 可分解为 distance 不足、dir_err 超限、ball_not_forward 三类。"
        "其中 dir_err=180° 表示球几乎未向前运动，属于触球失败而非单纯方向偏。"
        "改进方向（DESIGN.md 已记录但未实现）：触球点闭环对准、降低 randomization 幅度。",
        width=6.0,
    )
    add_para(doc, "10.5.3 PPO 强化学习路径", bold=True)
    add_para(
        doc,
        "E:/T1 在规则基线不稳后转向「参考动作 + 双腿关节残差」PPO，共迭代 rl_kick_balanced_v1~v12。"
        "eval_final 最高成功率出现在 v8（约 46.7%），仍低于规则基线 73.3%，且 direction_error 均值常 >90°。"
        "说明在 MuJoCo 全物理仿真上直接 RL 踢球，样本效率与 reward 设计均不足以替代手工 FSM+轨迹。",
    )
    add_figure_with_analysis(
        doc,
        figures["27_t1_v1_rl_evolution"],
        "图27 E:/T1 PPO 多版本 eval_final 成功率与跌倒率",
        "【图27 分析】",
        "蓝色柱为各版本 30 回合核心成功率，橙色为跌倒率；绿色虚线为规则基线 73.3%。"
        "v8 峰值 46.7% 后 v11~v12 回落，呈现过拟合 replay 与 eval 分布不一致的典型 RL 调参困境。"
        "当前 E:/tt1 将 RL 限于 Mock 困难配置，避免在 T1 全模型上重复此失败路径。",
        width=6.2,
    )
    add_para(doc, "10.5.4 与当前项目对比", bold=True)
    add_figure_with_analysis(
        doc,
        figures["28_t1_v1_vs_tt1"],
        "图28 E:/T1（第一次）vs E:/tt1（当前）关键指标对比",
        "【图28 分析】",
        "五维对比直观展示重构价值：穿门从 0% 到 100%，零跌倒从 0% 到 100%，平均球距与进球数同步提升。"
        "E:/T1 的历史价值在于验证了「直接 MuJoCo + smoothstep + 弱 balance」的上限，"
        "促使 E:/tt1 引入 Mock 优先、quintic 收腿、t1_kick_stable 系统调参与完整软件工程文档链。",
        width=6.2,
    )
    add_para(doc, "10.5.5 失败根因总结", bold=True)
    add_table(
        doc,
        ["#", "失败根因", "E:/T1 表现", "E:/tt1 对策"],
        [
            ["1", "架构耦合", "control 与 MuJoCo 一体", "Mock 优先 + 接口解耦"],
            ["2", "轨迹平滑性", "smoothstep 相位速度跳变", "Quintic + t1_phase_continuous"],
            ["3", "踢后平衡", "30/30 倾倒，踝力矩不足", "balance 调参 + stable YAML + 延长 recover"],
            ["4", "穿门距离", "球最远 1.34 m，门在 4 m", "strength/冲量 + field 场景 + 穿门 metrics"],
            ["5", "RL 路线", "12 版 PPO 未超 73% 基线", "Mock RL + 规则主路径"],
            ["6", "工程交付", "仅 DESIGN.md", "SRS/架构/验收/失败分析 18 文档"],
            ["7", "历史 Bug", "渲染/关键帧/执行器等多处", "测试覆盖 + adapter 容错"],
        ],
    )
    add_para(doc, "10.6 改进方向", bold=True)
    add_para(
        doc,
        "后续：真机标定、RL curriculum、ROS2 部署、CI 自动再生报告。"
        "答辩 PPT：docs/Booster_T1_答辩_PPT.pptx（83 段内嵌视频）。",
    )
    add_para(doc, "三条设计原则：（1）Mock 优先；（2）评估链完整（触球≠穿门）；（3）单路 quintic 收腿。")

    add_heading(doc, "11 参考资料", 1)
    add_para(doc, "11.1 项目文档", bold=True)
    add_table(
        doc,
        ["文档", "说明"],
        [
            ["software_requirements_specification.md", "需求规格说明书"],
            ["architecture_design.md", "概要设计说明书"],
            ["detailed_design.md", "详细设计说明书"],
            ["interface_specification.md", "接口说明文档"],
            ["test_plan.md / acceptance_report.md", "测试报告"],
            ["failure_case_analysis.md", "失败案例分析"],
            ["答辩深度学习手册.md", "答辩 Q&A"],
            ["project_report.md", "本报告 Markdown v4.0"],
        ],
    )
    add_para(doc, "11.2 外部参考", bold=True)
    add_para(doc, "• MuJoCo 文档：https://mujoco.readthedocs.io/")
    add_para(doc, "• Booster T1 模型：project3_kick_control/models/booster_t1/")
    add_para(doc, "• 课程 project_master_prompt.md 阶段划分与验收要求")

    add_heading(doc, "附录：输出文件索引", 1)
    add_table(
        doc,
        ["类型", "路径"],
        [
            ["CSV", "outputs/logs/trials.csv"],
            ["JSON 汇总", "outputs/reports/summary.json"],
            ["T1 批量", "outputs/t1_stable_batch_summary.json"],
            ["球场统计", "outputs/videos/field_batch/field_batch_summary.json"],
            ["演示视频", "outputs/videos/"],
            ["设计文档", "docs/"],
        ],
    )

    for path in (DOCX_FULL, DOCX_OUT_ALT, DOCX_OUT_ALT2, DOCX_OUT_ALT3, DOCX_OUT_ALT4):
        try:
            doc.save(path)
            print(f"Saved: {path}")
            return
        except PermissionError:
            continue
    raise PermissionError("所有 Word 文件均被占用，请关闭后重试")


def main() -> None:
    setup_matplotlib()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    ensure_t1_v1_snapshot()

    figures: dict[str, Path] = {}
    figures["01_system_architecture"] = fig_system_architecture()
    figures["02_control_flow"] = fig_control_flow()
    figures["03_state_machine"] = fig_state_machine()
    figures["04_algorithm_pipeline"] = fig_algorithm_pipeline()
    figures["05_experiment_success_rates"] = fig_experiment_success_rates()
    figures["06_t1_metrics"] = fig_t1_metrics()
    figures["07_chip_metrics"] = fig_chip_metrics()
    figures["08_failure_fix"] = fig_failure_timeline()
    figures["09_rl_training_curve"] = fig_rl_training_curve()
    figures["10_rl_eval_compare"] = fig_rl_eval_compare()
    figures["14_field_role_analysis"] = fig_field_role_analysis()
    figures["15_ball_trajectory"] = fig_ball_trajectory_success()
    figures["16_failure_breakdown"] = fig_failure_breakdown()
    figures["17_mock_failure_scatter"] = fig_mock_failure_scatter()
    figures["18_env_metrics_compare"] = fig_env_metrics_compare()
    figures["19_chip_tuning_evolution"] = fig_chip_tuning_evolution()
    figures["20_motion_realism_pipeline"] = fig_motion_realism_pipeline()
    figures["22_goal_tuning"] = fig_goal_tuning_route_b()
    figures["23_docs_outputs_index"] = fig_docs_outputs_index()
    figures["24_t1_v1_approach"] = fig_t1_v1_approach()
    figures["25_t1_v1_batch_eval"] = fig_t1_v1_batch_eval()
    figures["26_t1_v1_failure_reasons"] = fig_t1_v1_failure_reasons()
    figures["27_t1_v1_rl_evolution"] = fig_t1_v1_rl_evolution()
    figures["28_t1_v1_vs_tt1"] = fig_t1_v1_vs_tt1()
    figures.update(copy_existing_figures())

    build_document(figures)
    print(f"Generated {len(figures)} figures in {FIG_DIR}")


if __name__ == "__main__":
    main()

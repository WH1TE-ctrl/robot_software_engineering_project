#!/usr/bin/env python3
"""Generate 1-hour defense PPTX for Booster T1 kick control project."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "outputs" / "report_figures"
VID = ROOT / "outputs" / "videos"
def _t1_v1_root() -> Path:
    for root in (Path("/mnt/e/T1"), Path("E:/T1"), Path("E:\\T1"), ROOT.parent / "T1"):
        if (root / "outputs/eval_30/20260708_043046/trials.csv").exists():
            return root
    return Path("/mnt/e/T1")


T1_V1 = _t1_v1_root()
# 唯一答辩稿：主线 + 全部内嵌视频，答辩时无需切换其它 PPT
OUT = ROOT / "docs" / "Booster_T1_答辩_PPT.pptx"
OUT_FALLBACKS = (
    ROOT / "docs" / "Booster_T1_答辩_PPT_完整版.pptx",
    ROOT / "docs" / "Booster_T1_答辩_PPT_美化.pptx",
)

# ppt-master 美学：学术答辩 + dark-tech（参考 decks/重庆大学 + visual-style dark-tech）
class Theme:
    PRIMARY = RGBColor(0x00, 0x6B, 0xB7)      # CQU Blue
    DEEP = RGBColor(0x00, 0x4A, 0x82)
    SKY = RGBColor(0x3A, 0x9B, 0xD9)
    ACCENT = RGBColor(0xD4, 0xA8, 0x4B)       # 晨曦金
    BG = RGBColor(0xFA, 0xFC, 0xFF)
    CARD = RGBColor(0xE3, 0xF2, 0xFD)
    INK = RGBColor(0x1A, 0x2E, 0x44)
    BODY = RGBColor(0x33, 0x3D, 0x4A)
    MUTED = RGBColor(0x6B, 0x7B, 0x8C)
    WHITE = RGBColor(0xFF, 0xFF, 0xFF)
    SUCCESS = RGBColor(0x2E, 0x7D, 0x32)
    FOOTER = "Booster T1 仿人踢球控制系统 · 答辩"


_slide_counter = {"n": 0}


def _next_page() -> int:
    _slide_counter["n"] += 1
    return _slide_counter["n"]


def _reset_pages() -> None:
    _slide_counter["n"] = 0


def _add_light_bg(slide, prs: Presentation) -> None:
    bg = slide.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = Theme.BG
    bg.line.fill.background()
    # 顶部斜切色带（山城层叠意象）
    band = slide.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(0.22))
    band.fill.solid()
    band.fill.fore_color.rgb = Theme.PRIMARY
    band.line.fill.background()
    accent = slide.shapes.add_shape(1, 0, Inches(0.22), prs.slide_width, Inches(0.04))
    accent.fill.solid()
    accent.fill.fore_color.rgb = Theme.ACCENT
    accent.line.fill.background()


def _add_footer(slide, prs: Presentation, tag: str = "") -> None:
    pg = _slide_counter["n"]
    line = slide.shapes.add_shape(1, Inches(0.5), Inches(7.05), Inches(12.3), Pt(1.5))
    line.fill.solid()
    line.fill.fore_color.rgb = Theme.SKY
    line.line.fill.background()
    foot = slide.shapes.add_textbox(Inches(0.55), Inches(7.12), Inches(8), Inches(0.28))
    ft = foot.text_frame.paragraphs[0]
    ft.text = Theme.FOOTER + (f"  ·  {tag}" if tag else "")
    set_run(ft.runs[0], size=9, color=Theme.MUTED)
    num = slide.shapes.add_textbox(Inches(11.8), Inches(7.1), Inches(1.2), Inches(0.3))
    np = num.text_frame.paragraphs[0]
    np.text = str(pg)
    np.alignment = PP_ALIGN.RIGHT
    set_run(np.runs[0], size=10, color=Theme.PRIMARY, bold=True)


def _title_block(slide, title: str, y=0.42, size=24, color=None) -> None:
    tb = slide.shapes.add_textbox(Inches(0.65), Inches(y), Inches(12), Inches(0.75))
    p = tb.text_frame.paragraphs[0]
    p.text = title
    set_run(p.runs[0], size=size, bold=True, color=color or Theme.DEEP)


# Legacy aliases
NAVY = Theme.PRIMARY
DARK = Theme.INK
GRAY = Theme.MUTED
WHITE = Theme.WHITE
GREEN = Theme.SUCCESS
ORANGE = RGBColor(0xEF, 0x6C, 0x00)


def _load_json(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def _v1_summary() -> dict:
    snap = ROOT / "outputs/t1_v1_first_attempt/eval_30/20260708_043046/summary.json"
    live = T1_V1 / "outputs/eval_30/20260708_043046/summary.json"
    return _load_json(snap) or _load_json(live)


def _vid(*parts: str) -> Path | None:
    p = VID.joinpath(*parts)
    return p if p.exists() else None


def _v1_vid(*parts: str) -> Path | None:
    p = T1_V1.joinpath(*parts)
    return p if p.exists() else None


def _fig(name: str) -> Path | None:
    p = FIG / f"{name}.png"
    return p if p.exists() else None


def set_run(run, size=18, bold=False, color=None, name="微软雅黑"):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color or Theme.BODY
    run.font.name = name


def add_notes(slide, text: str, seconds: int = 60):
    notes = slide.notes_slide.notes_text_frame
    notes.text = f"【预计 {seconds}s】\n{text}"


def blank_slide(prs: Presentation):
    layout = prs.slide_layouts[6]  # blank
    return prs.slides.add_slide(layout)


def title_slide(prs, title: str, subtitle: str = "", seconds: int = 30):
    slide = blank_slide(prs)
    _next_page()
    # 深色封面：左下大色块
    deep = slide.shapes.add_shape(1, 0, Inches(3.2), prs.slide_width, Inches(4.3))
    deep.fill.solid()
    deep.fill.fore_color.rgb = Theme.DEEP
    deep.line.fill.background()
    mid = slide.shapes.add_shape(1, Inches(7.5), Inches(2.6), Inches(6), Inches(2.2))
    mid.fill.solid()
    mid.fill.fore_color.rgb = Theme.PRIMARY
    mid.line.fill.background()
    for cx, cy in [(11.5, 1.2), (12.0, 1.8), (10.8, 2.1)]:
        dot = slide.shapes.add_shape(9, Inches(cx), Inches(cy), Inches(0.08), Inches(0.08))
        dot.fill.solid()
        dot.fill.fore_color.rgb = Theme.ACCENT
        dot.line.fill.background()
    box = slide.shapes.add_textbox(Inches(0.9), Inches(1.5), Inches(11), Inches(1.8))
    tf = box.text_frame
    p = tf.paragraphs[0]
    p.text = title
    set_run(p.runs[0], size=36, bold=True, color=Theme.DEEP)
    if subtitle:
        box2 = slide.shapes.add_textbox(Inches(0.9), Inches(3.55), Inches(10.5), Inches(1.5))
        tf2 = box2.text_frame
        p2 = tf2.paragraphs[0]
        p2.text = subtitle
        set_run(p2.runs[0], size=16, color=Theme.WHITE)
    gold = slide.shapes.add_shape(1, Inches(0.9), Inches(3.35), Inches(2.2), Pt(4))
    gold.fill.solid()
    gold.fill.fore_color.rgb = Theme.ACCENT
    gold.line.fill.background()
    _add_footer(slide, prs, "封面")
    add_notes(slide, f"{title}\n{subtitle}", seconds)
    return slide


def section_slide(prs, title: str, subtitle: str = "", seconds: int = 30):
    slide = blank_slide(prs)
    _next_page()
    bg = slide.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = Theme.DEEP
    bg.line.fill.background()
    cut = slide.shapes.add_shape(1, Inches(8.5), 0, Inches(5), prs.slide_height)
    cut.fill.solid()
    cut.fill.fore_color.rgb = Theme.PRIMARY
    cut.line.fill.background()
    num = slide.shapes.add_textbox(Inches(0.7), Inches(1.0), Inches(4), Inches(1.5))
    np = num.text_frame.paragraphs[0]
    part_label = ""
    if title.startswith("Part "):
        part_label = title.split()[0].replace("Part", "P")
    elif title.startswith("阶段"):
        part_label = "▶"
    np.text = part_label
    set_run(np.runs[0], size=72, bold=True, color=Theme.SKY)
    box = slide.shapes.add_textbox(Inches(0.75), Inches(2.8), Inches(10), Inches(2.5))
    tf = box.text_frame
    p = tf.paragraphs[0]
    p.text = title
    set_run(p.runs[0], size=34, bold=True, color=Theme.WHITE)
    if subtitle:
        p2 = tf.add_paragraph()
        p2.text = subtitle
        p2.space_before = Pt(12)
        set_run(p2.runs[0], size=18, color=Theme.CARD)
    bar = slide.shapes.add_shape(1, Inches(0.75), Inches(5.5), Inches(2.5), Pt(5))
    bar.fill.solid()
    bar.fill.fore_color.rgb = Theme.ACCENT
    bar.line.fill.background()
    _add_footer(slide, prs, "章节")
    add_notes(slide, title + "\n" + subtitle, seconds)
    return slide


def bullet_slide(
    prs,
    title: str,
    bullets: list[str],
    notes: str = "",
    seconds: int = 60,
    sub_bullets: list[list[str]] | None = None,
):
    slide = blank_slide(prs)
    _next_page()
    _add_light_bg(slide, prs)
    _title_block(slide, title, size=26, color=Theme.DEEP)
    card = slide.shapes.add_shape(1, Inches(0.55), Inches(1.15), Inches(12.2), Inches(5.75))
    card.fill.solid()
    card.fill.fore_color.rgb = Theme.WHITE
    card.line.color.rgb = Theme.SKY
    card.line.width = Pt(1)
    body = slide.shapes.add_textbox(Inches(0.85), Inches(1.35), Inches(11.6), Inches(5.35))
    tf = body.text_frame
    tf.word_wrap = True
    for i, b in enumerate(bullets):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.text = b
        para.level = 0
        para.space_after = Pt(8)
        set_run(para.runs[0], size=17)
        if sub_bullets and i < len(sub_bullets):
            for sub in sub_bullets[i]:
                sp = tf.add_paragraph()
                sp.text = sub
                sp.level = 1
                set_run(sp.runs[0], size=15, color=Theme.MUTED)
    _add_footer(slide, prs)
    add_notes(slide, notes or title + "\n" + "\n".join(bullets), seconds)
    return slide


def image_slide(
    prs,
    title: str,
    fig_name: str,
    analysis: str,
    caption: str = "",
    seconds: int = 75,
):
    slide = blank_slide(prs)
    _next_page()
    _add_light_bg(slide, prs)
    _title_block(slide, title, size=22)
    frame = slide.shapes.add_shape(1, Inches(0.45), Inches(0.92), Inches(12.4), Inches(5.95))
    frame.fill.solid()
    frame.fill.fore_color.rgb = Theme.WHITE
    frame.line.color.rgb = Theme.PRIMARY
    frame.line.width = Pt(1.25)
    path = _fig(fig_name)
    if path:
        slide.shapes.add_picture(str(path), Inches(0.55), Inches(1.02), width=Inches(12.2))
    else:
        miss = slide.shapes.add_textbox(Inches(2), Inches(3), Inches(9), Inches(1))
        miss.text_frame.text = f"[图片缺失: {fig_name}]"
    if caption:
        cap = slide.shapes.add_textbox(Inches(0.6), Inches(6.82), Inches(12), Inches(0.35))
        cap.text_frame.paragraphs[0].text = caption
        set_run(cap.text_frame.paragraphs[0].runs[0], size=10, color=Theme.MUTED)
    pill = slide.shapes.add_shape(1, Inches(0.55), Inches(0.48), Inches(1.1), Inches(0.28))
    pill.fill.solid()
    pill.fill.fore_color.rgb = Theme.ACCENT
    pill.line.fill.background()
    pt = slide.shapes.add_textbox(Inches(0.58), Inches(0.49), Inches(1.0), Inches(0.25))
    pt.text_frame.paragraphs[0].text = "图表"
    set_run(pt.text_frame.paragraphs[0].runs[0], size=9, bold=True, color=Theme.DEEP)
    _add_footer(slide, prs, "数据可视化")
    add_notes(slide, f"{title}\n\n【图表分析】\n{analysis}", seconds)
    return slide


def video_slide(
    prs,
    title: str,
    video_path: Path | None,
    analysis: str,
    seconds: int = 120,
):
    slide = blank_slide(prs)
    _next_page()
    _add_light_bg(slide, prs)
    _title_block(slide, title, size=20)
    # 深色视频框（dark-tech 风格）
    vframe = slide.shapes.add_shape(1, Inches(1.0), Inches(0.95), Inches(11.3), Inches(5.35))
    vframe.fill.solid()
    vframe.fill.fore_color.rgb = RGBColor(0x0D, 0x21, 0x37)
    vframe.line.color.rgb = Theme.SKY
    vframe.line.width = Pt(2)
    badge = slide.shapes.add_shape(1, Inches(1.05), Inches(1.0), Inches(1.3), Inches(0.32))
    badge.fill.solid()
    badge.fill.fore_color.rgb = Theme.PRIMARY
    badge.line.fill.background()
    bt = slide.shapes.add_textbox(Inches(1.08), Inches(1.02), Inches(1.2), Inches(0.28))
    bt.text_frame.paragraphs[0].text = "▶ 视频"
    set_run(bt.text_frame.paragraphs[0].runs[0], size=9, bold=True, color=Theme.WHITE)
    if video_path and video_path.exists():
        try:
            slide.shapes.add_movie(
                str(video_path),
                Inches(1.15),
                Inches(1.45),
                Inches(11.0),
                Inches(4.75),
                mime_type="video/mp4",
            )
        except Exception as exc:
            err = slide.shapes.add_textbox(Inches(1.5), Inches(3), Inches(10), Inches(1))
            err.text_frame.text = f"视频嵌入失败: {video_path.name} ({exc})"
            set_run(err.text_frame.paragraphs[0].runs[0], size=12, color=Theme.WHITE)
    else:
        miss = slide.shapes.add_textbox(Inches(1.5), Inches(3), Inches(10), Inches(1))
        miss.text_frame.text = f"[视频缺失: {video_path}]"
    ana = slide.shapes.add_textbox(Inches(0.6), Inches(6.38), Inches(12), Inches(0.85))
    tf = ana.text_frame
    tf.word_wrap = True
    tf.paragraphs[0].text = analysis
    set_run(tf.paragraphs[0].runs[0], size=11, color=Theme.BODY)
    _add_footer(slide, prs, "实验录像")
    add_notes(
        slide,
        f"{title}\n\n【视频分析】\n{analysis}\n\n路径: {video_path}",
        seconds,
    )
    return slide


def _analysis_for_video(rel: str, phase: str) -> str:
    """Generate analysis text from relative path under outputs/videos/."""
    name = Path(rel).name
    base = {
        "mock_demo.mp4": "Mock 环境总演示：验证 FSM 六段动作与评估输出，无需 MuJoCo 即可 UT/IT。",
        "mock-trial-0001.mp4": "Mock 单次 trial 录制：对应批量脚本单次运行，产出 CSV 一行记录。",
        "mujoco-trial-0001.mp4": "首次 MuJoCo 联调：T1 模型加载、触球、EvaluationLog 闭环。",
        "mujoco-missing-model.mp4": "容错演示：模型路径为空时 adapter 不崩溃，仍写 failure_reason。",
        "t1_kick.mp4": "早期 T1 踢球：初始 PD+关键帧在 menagerie 模型上的首版演示。",
        "t1_kick_baseline_repro.mp4": "Baseline 复现：后续 stability 五组变体对比的参照 seed。",
        "t1_kick_lower_strength.mp4": "调参变体 A：降低 kick.strength，减轻触球后躯干冲击。",
        "t1_kick_slower_recover.mp4": "调参变体 B：延长 RECOVER 阶段，降低 RECOVER 跌倒率。",
        "t1_kick_stronger_balance.mp4": "调参变体 C：增强 balance 增益，改善踢后姿态恢复。",
        "t1_kick_stable.mp4": "Stable 定稿配置：收敛为 t1_kick_stable.yaml 的演示录像。",
        "t1_kick_demo.mp4": "答辩推荐演示：完整平踢 + 零跌倒，对应 30/30 batch 主配置。",
        "t1_kick_field_demo.mp4": "M-Field 球场场景首次集成：穿门判定 + face_goal 瞄准。",
        "flat-42.mp4": "平射 seed-42：固定随机种子可复现平射弹道。",
        "flat-43.mp4": "平射 seed-43：同上，验证重复性。",
        "flat-44.mp4": "平射 seed-44：同上，验证重复性。",
        "chip-42.mp4": "挑射 seed-42：chip 模式早期调参留档。",
        "chip-43.mp4": "挑射 seed-43：loft/z_boost 迭代过程中的留档。",
        "chip-44.mp4": "挑射 seed-44：接近最终 cross_z 1.55–1.62m 参数。",
        "f.mp4": "Field 场景快速烟测片段。",
        "t.mp4": "T1 场景快速烟测片段。",
    }
    if name in base:
        return f"【{phase}】{base[name]}"
    if name.startswith("trial-"):
        n = name.replace("trial-", "").replace(".mp4", "")
        return (
            f"【{phase}】T1 stable 30 trials 第 {int(n)} 段。"
            "批量脚本 run_t1_stable_batch.py 固定 seed 输出；"
            "答辩可抽样播放，完整 30 段证明 0 跌倒与可复现性。"
        )
    if "t1_kick_field_" in name:
        idx = name.split("_")[-1].replace(".mp4", "")
        return (
            f"【{phase}】Field batch 站位 #{idx}：12 档 preset 之一，"
            "face_goal 自动对准球门；本 batch 汇总 30/30 穿门。"
        )
    if "t1_chip_kick_" in name:
        idx = name.split("_")[-1].replace(".mp4", "")
        return (
            f"【{phase}】Chip batch 第 {idx} 段：挑射过门 cross_z 约 1.55–1.62m，"
            "双视角/侧视展示触球与过门高度。"
        )
    return f"【{phase}】开发过程留档：{rel}"


def _collect_tt1_video_phases() -> list[dict]:
    """All video categories under outputs/videos in development timeline order."""
    phases: list[dict] = []

    def add(phase: str, subtitle: str, paths: list[Path | None], seconds: int = 40):
        files = [p for p in paths if p and p.exists()]
        if files:
            phases.append({"phase": phase, "subtitle": subtitle, "files": files, "seconds": seconds})

    add(
        "阶段1 · Mock 抽象环境",
        "Mock 优先：无 MuJoCo 验证 FSM + 评估 + 批量",
        [_vid("mock_demo.mp4"), _vid("mock-trial-0001.mp4")],
        50,
    )
    add(
        "阶段2 · MuJoCo 接入与容错",
        "T1 物理仿真联调 + 模型缺失 graceful fail",
        [_vid("mujoco-trial-0001.mp4"), _vid("mujoco-missing-model.mp4")],
        50,
    )
    add(
        "阶段3 · T1 早期踢球",
        "menagerie 模型首版平踢",
        [_vid("t1_kick.mp4"), _vid("t1_kick_baseline_repro.mp4")],
        45,
    )
    add(
        "阶段4 · 稳定性调参迭代（5 组变体 → stable）",
        "lower_strength / slower_recover / stronger_balance → stable",
        [
            _vid("t1_kick_lower_strength.mp4"),
            _vid("t1_kick_slower_recover.mp4"),
            _vid("t1_kick_stronger_balance.mp4"),
            _vid("t1_kick_stable.mp4"),
            _vid("t1_kick_demo.mp4"),
        ],
        55,
    )
    add(
        "阶段5 · 平射/球场场景集成",
        "固定 seed 平射 + M-Field field_demo",
        [
            _vid("flat-42.mp4"),
            _vid("flat-43.mp4"),
            _vid("flat-44.mp4"),
            _vid("f.mp4"),
            _vid("t.mp4"),
            _vid("t1_kick_field_demo.mp4"),
        ],
        40,
    )
    trials = [_vid(f"trial-{i:04d}.mp4") for i in range(1, 31)]
    add(
        "阶段6 · T1 stable 30 trials 全记录",
        "run_t1_stable_batch.py — 30 seed 逐条 MP4（100% / 0 跌倒）",
        trials,
        25,
    )
    fields = [_vid("field_batch", f"t1_kick_field_{i:02d}.mp4") for i in range(1, 31)]
    add(
        "阶段7 · Field 球场 30 段 batch 全记录",
        "run_t1_field_video_batch.py — 12 档站位 × 30 trials（30/30 穿门）",
        fields,
        25,
    )
    chips_batch = [_vid("chip_batch", f"t1_chip_kick_{i:02d}.mp4") for i in range(1, 4)]
    add(
        "阶段8 · Chip 挑射 batch",
        "run_t1_chip_video_batch.py — 3 段正式挑射（3/3 success）",
        chips_batch,
        60,
    )
    add(
        "阶段9 · Chip 调参 seed 留档",
        "chip-42/43/44 迭代过程录像",
        [_vid("chip-42.mp4"), _vid("chip-43.mp4"), _vid("chip-44.mp4")],
        45,
    )
    return phases


def add_tt1_video_timeline(prs: Presentation) -> int:
    """Insert full outputs/videos catalog; returns slide count added."""
    phases = _collect_tt1_video_phases()
    total_files = sum(len(p["files"]) for p in phases)
    n = 0

    section_slide(
        prs,
        "Part 5",
        f"开发全过程视频纪实（outputs/videos 共 {total_files} 段）",
        30,
    )
    n += 1

    overview_lines = []
    for p in phases:
        overview_lines.append(f"{p['phase']}：{len(p['files'])} 段 — {p['subtitle']}")
    bullet_slide(
        prs,
        "outputs/videos 视频索引（按开发时间线）",
        overview_lines,
        "答辩 1 小时无法逐段播放全部视频；本 Part 完整归档开发全过程。"
        "现场建议：每阶段选 1 段精讲，其余说明「已嵌入 PPT 可课后查看」。",
        90,
    )
    n += 1

    for p in phases:
        section_slide(prs, p["phase"], p["subtitle"], 20)
        n += 1
        for vf in p["files"]:
            rel = str(vf.relative_to(VID)).replace("\\", "/")
            title = f"{p['phase']} — {vf.name}"
            analysis = _analysis_for_video(rel, p["phase"])
            highlight = vf.name in {
                "mock_demo.mp4",
                "t1_kick_demo.mp4",
                "t1_kick_stable.mp4",
                "t1_chip_kick_01.mp4",
                "t1_kick_field_01.mp4",
                "trial-0001.mp4",
            }
            sec = p["seconds"] + (15 if highlight else 0)
            if highlight:
                analysis += " ★答辩建议精讲本段。"
            video_slide(prs, title, vf, analysis, sec)
            n += 1
    return n


def build_presentation() -> Presentation:
    _reset_pages()
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    v1 = _v1_summary()
    v1_rate = 100 * float(v1.get("rate", 0.7333))
    v1_goals = int(v1.get("goals", 0))
    v1_falls = int(v1.get("falls", 30))

    # ── Part 0 开场 ──
    title_slide(
        prs,
        "Booster T1 仿人踢球动作控制系统",
        f"题目三 · 答辩唯一稿（主线 + 83 段内嵌视频）\n{date.today().isoformat()} · E:/tt1",
        45,
    )
    bullet_slide(
        prs,
        "答辩文件说明（无需切换 PPT）",
        [
            "本文件为答辩唯一 PPT：精选主线 + Part 5 全部开发视频内嵌",
            "约 148 页 · outputs/videos 共 83 段 MP4，现场可按 Part 选讲",
            "书面细节见 docs/Booster_T1_踢球控制系统_完整项目报告.docx",
            "旧版「美化版 / 精选 50 页」已合并为本文件，请勿再切换",
        ],
        "开场 20 秒说明：评委只需打开这一份 PPT。",
        60,
    )
    bullet_slide(
        prs,
        "答辩议程（约 55 分钟 + Q&A）",
        [
            "Part 1  背景与需求（6 min）",
            "Part 2  第一次尝试 E:/T1 失败案例（12 min）★",
            "Part 3  系统架构与设计（10 min）",
            "Part 4  核心算法与难点攻关（10 min）",
            "Part 5  开发全过程视频纪实（outputs/videos 全类别，答辩选讲）",
            "Part 6  实验数据与图表（8 min）",
            "Part 7  软件工程交付（5 min）",
            "Part 8  总结与展望（5 min）",
        ],
        "按时间线讲述：先展示失败再展示重构价值，突出工程化与可复现性。",
        90,
    )
    bullet_slide(
        prs,
        "核心结论：本项目已达成 P0 验收并完成多项挑战功能",
        [
            "T1 stable 30 trials：四项成功率 100%，跌倒 0/30",
            "Field 球场：穿门 30/30；Chip 挑射：3/3，过门高度 1.55–1.62 m",
            "自动化测试 144 项；P0 一键验收 109 passed（2026-07-09）",
            "完整软件工程链：docs/ 18 份文档 + 28 张报告图 + 批量 CSV/JSON/MP4",
            "相较第一次 E:/T1：穿门 0→100%，跌倒 30→0，架构 Mock 优先",
        ],
        "开场 30 秒内让评委看到量化结果。",
        75,
    )

    # ── Part 1 背景 ──
    section_slide(prs, "Part 1", "背景与需求", 25)
    bullet_slide(
        prs,
        "任务来源与目标分级（SRS）",
        [
            "P0 最低验收：固定球位平踢、30 次统计、系统不崩溃 → ✅",
            "P1 建议功能：批量扰动、视频叠加、平衡开关 → ✅",
            "P2 挑战：高进球、高踢、RL、ROS2 → 高踢/field ✅；RL 部分；ROS2 ❌",
            "需求规模：FR-001~051、IR-001~010、CR-001~007",
        ],
        "对照 software_requirements_specification.md 追踪矩阵。",
        75,
    )
    bullet_slide(
        prs,
        "开发时间线：从 E:/T1 失败到 E:/tt1 验收",
        [
            "2026-07-08  E:/T1 第一次尝试（规则 73.3%，0 进球，30/30 跌倒）",
            "阶段 0–1   SRS、架构、接口、测试/验收计划",
            "2026-07-09  P0 验收 109 passed；T1 stable 30 batch",
            "阶段 16    RL、chip、field、穿门判定、动作真实感",
            "2026-07-14  chip 过门优化、完整报告 v3.0、答辩材料",
        ],
        "强调迭代式软件工程，而非一次性 demo。",
        90,
    )
    bullet_slide(
        prs,
        "最低验收对照（AT-001~020 摘要）",
        [
            "固定球位平踢 → ✅ T1 direction 100%",
            "30 次测试统计 → ✅ batch 脚本",
            "系统不崩溃 → ✅ adapter 容错",
            "动作六阶段完整 → ✅ FSM 12 状态",
            "软件工程交付 → ✅ 状态图/流程/算法/参数/测试/失败分析",
        ],
        "详见 acceptance_plan.md / acceptance_report.md",
        60,
    )
    image_slide(
        prs,
        "全项目文档与实验产物索引",
        "23_docs_outputs_index",
        "左列 docs/ 18 个 Markdown 覆盖需求→验收；右列 outputs/ 按 CSV、JSON、视频、RL 分类。"
        "答辩所有图表与数据均可由此索引追溯，体现软件工程可审计性。",
        "图23  docs/ + outputs/ 索引",
        60,
    )

    # ── Part 2 E:/T1 失败 ──
    section_slide(prs, "Part 2", "第一次尝试失败案例（E:/T1）", 30)
    bullet_slide(
        prs,
        "E:/T1 与 E:/tt1 技术路线对比",
        [
            "E:/T1：YAML → MuJoCoSoccerEnv → FSM → smoothstep 关键帧 → PD",
            "E:/tt1：TaskCommand → FSM → Quintic + Balance → Mock/MuJoCo 可替换",
            "插值：smoothstep（位置连续） vs Quintic（相位速度连续）",
            "文档：DESIGN.md 1 份 vs docs/ 18 份 + 追踪矩阵",
            "测试：pytest 21 vs 144 + 一键验收",
        ],
        "重构不是小修小补，而是架构级重来。",
        90,
    )
    image_slide(
        prs,
        "E:/T1 技术路线与六大局限",
        "24_t1_v1_approach",
        "无 Mock 层、smoothstep 非 quintic、30/30 倾倒、球门 x=4m 球仅 1.34m、"
        "RL 12 版未超规则基线、工程文档不足——这六条直接驱动 E:/tt1 设计决策。",
        "图24",
        90,
    )
    image_slide(
        prs,
        f"E:/T1 规则基线 30 次：成功率 {v1_rate:.1f}%，进球 {v1_goals}，跌倒 {v1_falls}/30",
        "25_t1_v1_batch_eval",
        "四象限：73.3% 核心成功但 0 进球；球位移集中在 0.8~1.3m；"
        "8 次失败为 distance/dir_err 问题；30/30 红色柱表示全部跌倒。",
        "图25  eval_30/20260708_043046",
        120,
    )
    video_slide(
        prs,
        "E:/T1 单次踢球演示",
        _v1_vid("outputs/demo_single.mp4"),
        "现象：机器人可完成摆腿触球，但球距有限、踢后缓慢前倾倒地。"
        "根因：开环 PD 倒立摆 + 踝力矩 ±20 N·m 不足。"
        "tt1 对策：balance 调参 + quintic 收腿 + t1_kick_stable.yaml。",
        120,
    )
    image_slide(
        prs,
        "E:/T1 八次失败原因分解",
        "26_t1_v1_failure_reasons",
        "distance(7)、dir_err(4)、ball_not_forward(2)；根因是 randomization 导致触球点偏移，"
        "偶发 dir_err=180° 表示球几乎未向前。",
        "图26",
        75,
    )
    video_slide(
        prs,
        "E:/T1 失败 trial：方向误差 180°（trial_000）",
        _v1_vid("outputs/eval_30/20260708_043046/trial_000.mp4"),
        "现象：球几乎未向前运动，direction_error=180°。"
        "根因：触球失败或脚背未有效击中球心。"
        "tt1：触球门控 + 锁球 + kick_aim 对准。",
        90,
    )
    video_slide(
        prs,
        "E:/T1 失败 trial：球位移不足（trial_011）",
        _v1_vid("outputs/eval_30/20260708_043046/trial_011.mp4"),
        "现象：ball_distance=0.44m < 0.5m 阈值。"
        "根因：触球点偏移 + power 随机噪声。"
        "tt1：固定球位 batch + 更稳定触球冲量模型。",
        90,
    )
    image_slide(
        prs,
        "E:/T1 PPO 残差 RL 多版本演进（未超越规则基线）",
        "27_t1_v1_rl_evolution",
        "v8 最高约 46.7%，仍低于规则 73.3%；说明 MuJoCo 全模型 RL 样本效率不足。"
        "tt1 将 RL 限于 Mock 困难配置，规则控制为主路径。",
        "图27",
        90,
    )
    image_slide(
        prs,
        "E:/T1 vs E:/tt1 关键指标五维对比",
        "28_t1_v1_vs_tt1",
        "穿门 0%→100%，零跌倒 0%→100%，平均球距 0.9→3.9m，进球 0→30。"
        "这是答辩最核心的「重构价值」一页。",
        "图28",
        90,
    )
    bullet_slide(
        prs,
        "从 E:/T1 失败中提炼的三条设计原则",
        [
            "Mock 优先：抽象环境快速迭代，MuJoCo 只做最终验证",
            "评估链完整：触球成功 ≠ 穿门成功，必须含 goal_crossing / cross_z",
            "单路收腿控制：禁止 env 与 FSM 双路 blend，专用 quintic 收腿",
        ],
        "这三条原则贯穿后续架构与算法章节。",
        60,
    )

    # ── Part 3 架构 ──
    section_slide(prs, "Part 3", "系统架构与设计", 25)
    image_slide(
        prs,
        "系统总体架构：四类公共接口解耦",
        "01_system_architecture",
        "TaskCommand → FSM → Controller → RobotAction → Environment → Evaluator → CSV/JSON/MP4。"
        "Mock 与 MuJoCo 可互换，单次失败不中断批量。",
        "图1",
        75,
    )
    image_slide(
        prs,
        "控制流程：主链、失误分支、批量循环、四路输出",
        "02_control_flow",
        "左侧平滑回路表示 FSM 未终止时的周期控制；右侧红色为 failure 分支；"
        "底部 CSV/JSON/图/MP4 体现可验收性。",
        "图2",
        75,
    )
    image_slide(
        prs,
        "踢球 FSM：12 状态映射作业六段动作",
        "03_state_machine",
        "PREPARE→…→STABLE 覆盖准备/支撑/摆腿/触球/收腿/恢复；"
        "chip 与 stable 共用 FSM，差异在 YAML 与触球冲量。",
        "图3",
        75,
    )
    bullet_slide(
        prs,
        "Mock 优先策略（architecture_design.md）",
        [
            "control 层不直接 import MuJoCo",
            "Mock 环境支持概率触球、失败模式注入，用于 UT/IT",
            "MuJoCo adapter 模型缺失时 graceful fail，仍输出 EvaluationLog",
            "相同 seed 可复现 batch 实验",
        ],
        "对比 E:/T1 每次调参都需完整物理仿真。",
        75,
    )
    image_slide(
        prs,
        "控制算法链路：Quintic + Balance + 触球门控",
        "04_algorithm_pipeline",
        "build_phase_targets → QuinticPlanner → BalanceController → PD；"
        "触球后 begin_post_contact_retract 专用 quintic 收腿 0.52+0.75s。",
        "图4",
        90,
    )
    bullet_slide(
        prs,
        "四套 YAML 配置体系",
        [
            "default_kick.yaml — Mock 基线",
            "t1_kick_stable.yaml — T1 推荐（30/30 零跌倒）",
            "t1_kick_field.yaml — M-Field 12 档站位 + face_goal",
            "t1_chip_kick.yaml — 挑射：loft/z_boost/cross_z 调参",
        ],
        "参数与场景解耦，便于分工与回归测试。",
        60,
    )

    # ── Part 4 算法难点 ──
    section_slide(prs, "Part 4", "核心算法与难点攻关", 25)
    image_slide(
        prs,
        "T1 稳定性调参：五组变体 → t1_kick_stable",
        "08_failure_fix",
        "RECOVER 阶段 robot_fell 曾频发；通过 strength↓、延长 retract/recover、增强 balance 实现 0/30 跌倒。",
        "图8",
        90,
    )
    bullet_slide(
        prs,
        "Chip 挑射七轮用户反馈（chip_kick_session_summary.md）",
        [
            "误触球 → 触球门控 FORWARD_SWING/CONTACT + 锁球",
            "脚刮球压平弹道 → horizontal_impulse_scale↓",
            "过门偏低 ~1.35m → loft/z_boost↑、spawn 前移",
            "收腿抽帧 → 去 env blend，begin_post_contact_retract",
            "最终：chip_success 3/3，cross_z 1.55–1.62 m",
        ],
        "体现真实迭代开发过程。",
        90,
    )
    image_slide(
        prs,
        "Chip 指标：峰高、过门 cross_z、球速",
        "07_chip_metrics",
        "cross_z 比峰高更能反映进门观感；三档 preset + face_goal 保证瞄准球门中心。",
        "图7",
        75,
    )
    image_slide(
        prs,
        "Chip 调参演进：A3 前 1.35m → 最终 ~1.58m",
        "19_chip_tuning_evolution",
        "七轮反馈驱动参数迭代；horizontal_impulse_scale 避免脚刮球。",
        "图19",
        75,
    )
    image_slide(
        prs,
        "动作真实感：触球 snap、双路收腿 → quintic 单路收腿",
        "20_motion_realism_pipeline",
        "去掉 env 0.16s blend 与 FSM 双路控制；t1_phase_continuous 保证相位速度连续。",
        "图20",
        90,
    )

    bullet_slide(
        prs,
        "球场集成八大难点（conversation_summary.md）",
        [
            "WSL/Windows 路径混用 → 统一 /mnt/e/tt1",
            "穿门判定与 cross_z 指标",
            "多 preset 站位 + kick_aim face_goal",
            "Live Viewer vs MuJoCo Studio（XML 不会自动踢球）",
            "chip 与 stable 独立 YAML",
        ],
        "答辩常见问题预备。",
        75,
    )
    image_slide(
        prs,
        "路线 B：困难 Mock goal_success 调参（strength 0.75→0.90）",
        "22_goal_tuning",
        "strength=0.75 时 17/30 short_of_goal_line；0.90 后 goal_success 96.7%。"
        "说明评估链必须含 ball_crossed_goal_mouth。",
        "图22",
        75,
    )

    # ── Part 5 开发全过程视频（outputs/videos 全部类别）──
    add_tt1_video_timeline(prs)

    # ── Part 6 实验数据与图表 ──
    section_slide(prs, "Part 6", "实验数据与图表汇总", 25)
    image_slide(
        prs,
        "四环境成功率对比",
        "05_experiment_success_rates",
        "Mock baseline 与 T1 stable 四项 100%；Field goal 100%；困难 Mock ~97% 为调参对照。",
        "图5",
        75,
    )
    image_slide(
        prs,
        "T1 stable 30 trials：方向误差 + 球距分布",
        "06_t1_metrics",
        "方向误差 ±5° 内，零跌倒，无离群 seed——可批量验收。",
        "图6",
        75,
    )
    image_slide(
        prs,
        "球场 12 档战术站位：进球率与球速",
        "14_field_role_analysis",
        "12 preset 全部 100% 进球；face_goal 保证侧向 spawn 仍对准球门。",
        "图14",
        75,
    )
    image_slide(
        prs,
        "成功案例球轨迹 + 跨环境指标对比",
        "15_ball_trajectory",
        "触球时刻斜率突变，之后匀速至门线；图18 三环境 direction/goal 对齐。",
        "图15（另见 18_env_metrics_compare）",
        75,
    )
    image_slide(
        prs,
        "T1 / Field / Mock 核心指标对比",
        "18_env_metrics_compare",
        "跨环境一致性是 Mock 优先策略成功的证据。",
        "图18",
        60,
    )
    image_slide(
        prs,
        "全项目 failure_breakdown 失误统计",
        "16_failure_breakdown",
        "历史 short_of_goal_line 已通过 goal tuning 修复；当前 T1/field/chip 主路径近零失败。",
        "图16",
        60,
    )
    image_slide(
        prs,
        "残差 PPO 训练曲线（困难 Mock）",
        "09_rl_training_curve",
        "rl_hard 64 rollouts 有真实波动；简单 Mock 回报饱和解释「水平直线」非 bug。",
        "图9",
        75,
    )
    image_slide(
        prs,
        "残差 PPO vs 规则基线四维对比",
        "10_rl_eval_compare",
        "诚实结论：RL 尚未稳定超越规则基线；架构已预留 residual 接口。P2 部分完成。",
        "图10",
        75,
    )
    bullet_slide(
        prs,
        "挑战功能完成度",
        [
            "平踢高进球率 → ✅ T1 + Field 100%",
            "高踢/挑射 → ✅ 3/3 chip_success",
            "踢后平衡 → ✅ 0/30 跌倒",
            "强化学习 → ⚠️ 有曲线，未超基线",
            "模仿学习 / ROS2 → ❌ 接口预留",
        ],
        "数据诚实是答辩加分项。",
        60,
    )

    # ── Part 7 工程交付 ──
    section_slide(prs, "Part 7", "软件工程交付", 25)
    bullet_slide(
        prs,
        "docs/ 18 份文档清单",
        [
            "SRS · 架构 · 详细设计 · 接口规范",
            "测试计划 · 验收计划 · 验收报告",
            "失败分析 · stable/goal/chip/RL 专题报告",
            "field/live 使用说明 · project_report.md v3.0",
        ],
        "完整追踪矩阵 FR→设计→测试→验收。",
        75,
    )
    bullet_slide(
        prs,
        "测试体系",
        [
            "单元测试 tests/unit + 集成 tests/integration → 144 collected",
            "一键验收 bash scripts/run_acceptance.sh → P0 返回码 0",
            "T1 batch：run_t1_stable_batch.py --trials 30",
            "Chip/Field 视频 batch 脚本",
        ],
        "acceptance_report.md：2026-07-09 109 passed",
        60,
    )
    bullet_slide(
        prs,
        "命令速查（演示用）",
        [
            "pytest tests/unit tests/integration -v",
            "python scripts/run_t1_stable_batch.py --trials 30",
            "python scripts/run_t1_chip_video_batch.py --count 3",
            "python scripts/run_t1_field_video_batch.py --count 30",
            "python scripts/generate_project_report_docx.py",
        ],
        "现场可复现任意实验。",
        45,
    )
    bullet_slide(
        prs,
        "Live Viewer vs MuJoCo Studio",
        [
            "Studio 打开 t1_soccer.xml：仅裸物理，机器人不会主动踢球",
            "正确入口：run_live_viewer / run_viewer_kick.py 执行 Python FSM",
            "批量实验用 headless + MP4 输出",
        ],
        "预判评委常见误区。",
        45,
    )

    # ── Part 8 总结 ──
    section_slide(prs, "Part 8", "总结与展望", 25)
    bullet_slide(
        prs,
        "成果三板斧",
        [
            "可验收：P0 通过，AT 对照完整",
            "可复现：seed 固定 batch，JSON/CSV/MP4 链完整",
            "可扩展：四类接口，Mock/MuJoCo/RL 可替换",
        ],
        "",
        60,
    )
    bullet_slide(
        prs,
        "创新点与局限",
        [
            "创新：E:/T1→tt1 重构叙事；cross_z 过门指标；quintic 单路收腿",
            "局限：演示级 kinematic；RL 未上 T1；ROS2/模仿学习未做",
            "展望：真机标定、RL curriculum、全身协同、CI 自动再生报告",
        ],
        "",
        75,
    )
    bullet_slide(
        prs,
        "Q&A 预备",
        [
            "Q: 为何不用 RL 做主路径？ A: E:/T1 12 版 PPO 未超 73% 规则基线",
            "Q: Mock 可信吗？ A: 困难 Mock 调参 + MuJoCo T1/field 100% 交叉验证",
            "Q: 踝力矩不足怎么办？ A: balance 增益 + stable 姿态 + 延长 recover",
            "Q: chip 如何过横梁？ A: loft/z_boost/cross_z 七轮迭代",
        ],
        "感谢聆听！",
        90,
    )
    title_slide(prs, "谢谢！", "Booster T1 仿人踢球动作控制系统 · 欢迎提问", 30)

    return prs


def main() -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        from generate_project_report_docx import ensure_t1_v1_snapshot, setup_matplotlib

        setup_matplotlib()
        # Regenerate report figures if missing
        fig_dir = ROOT / "outputs" / "report_figures"
        if not (fig_dir / "01_system_architecture.png").exists():
            import generate_project_report_docx as gr

            gr.main()
        ensure_t1_v1_snapshot()
    except ImportError:
        pass

    prs = build_presentation()
    phases = _collect_tt1_video_phases()
    n_vids = sum(len(p["files"]) for p in phases)
    saved = []
    for path in (OUT, *OUT_FALLBACKS):
        try:
            prs.save(path)
            saved.append(path)
            print(f"Saved: {path} ({len(prs.slides)} slides, {n_vids} videos embedded)")
        except PermissionError:
            continue
    if not saved:
        raise PermissionError("PPT 文件被占用，请关闭 PowerPoint 后重试")
    print(f"Primary defense deck: {OUT}")


if __name__ == "__main__":
    main()

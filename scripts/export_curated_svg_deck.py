#!/usr/bin/env python3
"""Regenerate curated defense SVG deck with UTF-8 encoding (Windows-safe export)."""
from __future__ import annotations

from pathlib import Path

PROJ = Path(r"E:\tt1\projects\booster-t1-defense-curated_ppt169_20260714")
OUT = PROJ / "svg_output"
LOGO_W = "../images/cqu_logo_white.png"
LOGO_B = "../images/cqu_logo.png"


def header(title: str, page: int) -> str:
    return f"""  <defs><linearGradient id="hg" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="#004A82"/><stop offset="100%" stop-color="#006BB7"/></linearGradient></defs>
  <rect width="1280" height="720" fill="#FAFCFF"/>
  <polygon points="0,0 1280,0 1280,70 0,90" fill="url(#hg)"/>
  <text x="60" y="55" fill="#FFFFFF" font-family="Microsoft YaHei, Arial, sans-serif" font-size="24" font-weight="bold">{title}</text>
  <image x="1040" y="12" width="200" height="50" xlink:href="{LOGO_W}" preserveAspectRatio="xMidYMid meet"/>"""


def footer(page: int, section: str = "") -> str:
    sec = f'  <text x="640" y="685" text-anchor="middle" fill="#6B7B8C" font-family="Microsoft YaHei, Arial, sans-serif" font-size="12">{section}</text>\n' if section else ""
    return f"""{sec}  <rect x="1180" y="665" width="40" height="28" fill="#006BB7" rx="4"/>
  <text x="1200" y="685" text-anchor="middle" fill="#FFFFFF" font-family="Arial, sans-serif" font-size="13" font-weight="bold">{page:02d}</text>
</svg>"""


def wrap(body: str) -> str:
    return '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1280 720">\n' + body + "\n"


def chapter(num: str, title: str, desc: str) -> str:
    return wrap(f"""  <rect width="1280" height="720" fill="#004A82"/>
  <text x="60" y="580" fill="#FFFFFF" fill-opacity="0.06" font-family="Arial, sans-serif" font-size="400" font-weight="bold">{num}</text>
  <rect x="60" y="200" width="4" height="120" fill="#D4A84B"/>
  <text x="80" y="300" fill="#FFFFFF" font-family="Arial, sans-serif" font-size="72" font-weight="bold">{num}</text>
  <text x="80" y="420" fill="#FFFFFF" font-family="Microsoft YaHei, Arial, sans-serif" font-size="44" font-weight="bold">{title}</text>
  <text x="80" y="480" fill="#FFFFFF" fill-opacity="0.7" font-family="Microsoft YaHei, Arial, sans-serif" font-size="18">{desc}</text>
  <image x="1020" y="640" width="220" height="60" xlink:href="{LOGO_W}" preserveAspectRatio="xMidYMid meet"/>
</svg>""")


def image_page(page: int, title: str, img: str, caption: str = "") -> str:
    cap = f'  <text x="60" y="665" fill="#6B7B8C" font-family="Microsoft YaHei, Arial, sans-serif" font-size="11">{caption}</text>\n' if caption else ""
    return wrap(header(title, page) + f"""
  <image x="60" y="100" width="1160" height="530" xlink:href="../images/{img}" preserveAspectRatio="xMidYMid meet"/>
{cap}""" + footer(page))


def bullet_page(page: int, title: str, bullets: list[str], note: str = "") -> str:
    lines = ""
    y = 180
    for b in bullets:
        lines += f'  <circle cx="90" cy="{y-5}" r="6" fill="#006BB7"/>\n'
        lines += f'  <text x="110" y="{y}" fill="#333D4A" font-family="Microsoft YaHei, Arial, sans-serif" font-size="16">{b}</text>\n'
        y += 40
    note_line = f'  <text x="640" y="620" text-anchor="middle" fill="#006BB7" font-family="Microsoft YaHei, Arial, sans-serif" font-size="15">{note}</text>\n' if note else ""
    return wrap(header(title, page) + lines + note_line + footer(page))


PAGES: list[tuple[str, str]] = []


def add(name: str, content: str) -> None:
    PAGES.append((name, content))


add("01_cover", wrap(f"""  <defs>
    <linearGradient id="lg" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#003D6B"/><stop offset="100%" stop-color="#006BB7"/></linearGradient>
    <linearGradient id="gl" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="#B8860B"/><stop offset="50%" stop-color="#D4A84B"/><stop offset="100%" stop-color="#B8860B"/></linearGradient>
  </defs>
  <rect width="1280" height="720" fill="#FFFFFF"/>
  <rect x="0" y="0" width="450" height="720" fill="url(#lg)"/>
  <rect x="448" y="100" width="4" height="520" fill="url(#gl)"/>
  <image x="75" y="260" width="300" height="90" xlink:href="{LOGO_W}" preserveAspectRatio="xMidYMid meet"/>
  <text x="860" y="260" text-anchor="middle" fill="#1A2E44" font-family="Microsoft YaHei, Arial, sans-serif" font-size="40" font-weight="bold">Booster T1 仿人踢球</text>
  <text x="860" y="310" text-anchor="middle" fill="#1A2E44" font-family="Microsoft YaHei, Arial, sans-serif" font-size="40" font-weight="bold">动作控制系统</text>
  <text x="860" y="360" text-anchor="middle" fill="#6B7B8C" font-family="Microsoft YaHei, Arial, sans-serif" font-size="18">题目三 · 答辩汇报精选版（50 页）</text>
  <text x="860" y="450" text-anchor="middle" fill="#333D4A" font-family="Microsoft YaHei, Arial, sans-serif" font-size="18">项目路径 E:/tt1 · 2026-07-14</text>
</svg>"""))

add("02_toc", wrap(header("答辩目录 · 约 55 分钟", 2) + """
  <text x="190" y="195" fill="#1A2E44" font-family="Microsoft YaHei, Arial, sans-serif" font-size="22" font-weight="bold">01 背景与需求</text>
  <text x="810" y="195" fill="#1A2E44" font-family="Microsoft YaHei, Arial, sans-serif" font-size="22" font-weight="bold">02 E:/T1 失败案例 ★</text>
  <text x="190" y="335" fill="#1A2E44" font-family="Microsoft YaHei, Arial, sans-serif" font-size="22" font-weight="bold">03 架构 · 算法 · 视频</text>
  <text x="810" y="335" fill="#1A2E44" font-family="Microsoft YaHei, Arial, sans-serif" font-size="22" font-weight="bold">04 实验数据与图表</text>
  <text x="190" y="475" fill="#1A2E44" font-family="Microsoft YaHei, Arial, sans-serif" font-size="22" font-weight="bold">05 工程交付</text>
  <text x="810" y="475" fill="#1A2E44" font-family="Microsoft YaHei, Arial, sans-serif" font-size="22" font-weight="bold">06 总结与 Q&amp;A</text>
""" + footer(2)))

add("03_core_conclusions", wrap(header("核心结论：P0 验收已达成", 3) + """
  <text x="210" y="260" text-anchor="middle" fill="#006BB7" font-family="Arial, sans-serif" font-size="48" font-weight="bold">100%</text>
  <text x="210" y="300" text-anchor="middle" fill="#333D4A" font-family="Microsoft YaHei, Arial, sans-serif" font-size="16">T1 stable 30/30 零跌倒</text>
  <text x="500" y="260" text-anchor="middle" fill="#006BB7" font-family="Arial, sans-serif" font-size="48" font-weight="bold">30/30</text>
  <text x="500" y="300" text-anchor="middle" fill="#333D4A" font-family="Microsoft YaHei, Arial, sans-serif" font-size="16">Field 穿门</text>
  <text x="790" y="260" text-anchor="middle" fill="#006BB7" font-family="Arial, sans-serif" font-size="48" font-weight="bold">3/3</text>
  <text x="790" y="300" text-anchor="middle" fill="#333D4A" font-family="Microsoft YaHei, Arial, sans-serif" font-size="16">Chip cross_z 1.55–1.62m</text>
  <text x="1080" y="260" text-anchor="middle" fill="#006BB7" font-family="Arial, sans-serif" font-size="48" font-weight="bold">144</text>
  <text x="1080" y="300" text-anchor="middle" fill="#333D4A" font-family="Microsoft YaHei, Arial, sans-serif" font-size="16">pytest 用例</text>
  <rect x="80" y="380" width="1120" height="120" fill="#004A82" rx="12"/>
  <text x="110" y="430" fill="#FFFFFF" font-family="Microsoft YaHei, Arial, sans-serif" font-size="17">相较 E:/T1：穿门 0→100% · 跌倒 30→0 · 球距 0.9→3.9m</text>
""" + footer(3)))

add("04_agenda", bullet_page(4, "答辩议程（约 55 分钟 + Q&amp;A）", [
    "Part 1 背景与需求（6 min）",
    "Part 2 E:/T1 失败案例（12 min）★",
    "Part 3 架构与设计（10 min）",
    "Part 4 算法攻关（10 min）",
    "Part 5 视频纪实（选讲）· Part 6 数据（8 min）",
    "Part 7 工程交付（5 min）· Part 8 总结（5 min）",
], "先失败再重构，突出工程化与可复现性"))

add("05_chapter_background", chapter("01", "背景与需求", "SRS 分级 · 时间线 · 产物索引"))
add("06_srs_requirements", bullet_page(6, "任务来源与目标分级（SRS）", [
    "P0 最低验收 → ✅",
    "P1 建议功能 → ✅",
    "P2 挑战：高踢/field ✅；RL 部分；ROS2 ❌",
    "FR-001~051 · IR-001~010 · CR-001~007",
]))
add("07_timeline", bullet_page(7, "开发时间线", [
    "2026-07-08 E:/T1：73.3% · 0 进球 · 30/30 跌倒",
    "阶段 0–1 SRS · 架构 · 测试计划",
    "2026-07-09 P0 验收 · T1 stable 30 batch",
    "阶段 16 RL · chip · field · 穿门判定",
    "2026-07-14 报告 v3.0 · 答辩材料",
]))
add("08_docs_index", image_page(8, "全项目文档与实验产物索引", "23_docs_outputs_index.png", "图23"))
add("09_chapter_t1_failure", chapter("02", "E:/T1 失败案例", "73.3% · 0 进球 · 30/30 跌倒"))
add("10_route_compare", bullet_page(10, "E:/T1 与 E:/tt1 技术路线对比", [
    "E:/T1：YAML → MuJoCo → smoothstep → PD",
    "E:/tt1：TaskCommand → Quintic + Balance → Mock/MuJoCo",
    "文档 1 份 vs 18 份 · pytest 21 vs 144",
], "架构级重来，非小修小补"))
add("11_t1_v1_approach", image_page(11, "E:/T1 技术路线与六大局限", "24_t1_v1_approach.png", "图24"))
add("12_t1_v1_batch", image_page(12, "E:/T1 规则基线 30 次", "25_t1_v1_batch_eval.png", "图25 · 73.3% · 0 进球 · 30/30 跌倒"))
add("13_t1_v1_demo", image_page(13, "E:/T1 演示现象", "06_t1_metrics.png", "完整 MP4 见 Booster_T1_答辩_PPT_美化.pptx"))
add("14_t1_v1_failures", image_page(14, "E:/T1 八次失败原因分解", "26_t1_v1_failure_reasons.png", "图26"))
add("15_t1_v1_rl", image_page(15, "E:/T1 PPO 演进（未超规则基线）", "27_t1_v1_rl_evolution.png", "图27"))
add("16_t1_vs_tt1", image_page(16, "E:/T1 vs E:/tt1 五维对比 ★", "28_t1_v1_vs_tt1.png", "答辩核心页"))
add("17_design_principles", bullet_page(17, "三条设计原则", [
    "Mock 优先：抽象环境快速迭代",
    "评估链完整：含 goal_crossing / cross_z",
    "单路 quintic 收腿：禁止双路 blend",
]))
add("18_chapter_architecture", chapter("03", "系统架构与设计", "四类接口 · Mock 优先 · YAML"))
add("19_system_architecture", image_page(19, "系统总体架构", "01_system_architecture.png", "图1"))
add("20_control_flow", image_page(20, "控制流程", "02_control_flow.png", "图2"))
add("21_state_machine", image_page(21, "踢球 FSM 12 状态", "03_state_machine.png", "图3"))
add("22_algorithm_pipeline", image_page(22, "控制算法链路", "04_algorithm_pipeline.png", "图4"))
add("23_mock_yaml", bullet_page(23, "Mock 优先与四套 YAML", [
    "default_kick.yaml — Mock 基线",
    "t1_kick_stable.yaml — 30/30 零跌倒",
    "t1_kick_field.yaml — 12 档站位",
    "t1_chip_kick.yaml — 挑射 loft/cross_z",
]))
add("24_chapter_algorithms", chapter("04", "核心算法与难点攻关", "稳定性 · Chip · 动作真实感"))
add("25_t1_stable_tuning", image_page(25, "T1 稳定性调参", "08_failure_fix.png", "图8"))
add("26_chip_iterations", bullet_page(26, "Chip 挑射七轮迭代", [
    "误触球 → 触球门控 + 锁球",
    "脚刮球 → horizontal_impulse_scale↓",
    "过门偏低 → loft/z_boost↑",
    "收腿抽帧 → quintic 单路收腿",
    "最终：3/3 · cross_z 1.55–1.62 m",
]))
add("27_chip_metrics", image_page(27, "Chip 指标", "07_chip_metrics.png", "图7"))
add("28_chip_tuning", image_page(28, "Chip 调参演进", "19_chip_tuning_evolution.png", "图19"))
add("29_motion_realism", image_page(29, "动作真实感", "20_motion_realism_pipeline.png", "图20"))
add("30_chapter_videos", chapter("05", "开发全过程视频纪实", "83 段 MP4 · 完整版见美化 PPT"))
add("31_video_mock", wrap(header("Mock 环境演示", 31) + """
  <rect x="200" y="120" width="880" height="440" fill="#004A82" rx="8"/>
  <text x="640" y="320" text-anchor="middle" fill="#FFFFFF" font-family="Microsoft YaHei, Arial, sans-serif" font-size="28">mock_demo.mp4</text>
  <text x="640" y="600" text-anchor="middle" fill="#6B7B8C" font-family="Microsoft YaHei, Arial, sans-serif" font-size="14">嵌入视频见 Booster_T1_答辩_PPT_美化.pptx</text>
""" + footer(31)))
add("32_video_mujoco", wrap(header("MuJoCo 物理仿真", 32) + """
  <rect x="200" y="120" width="880" height="440" fill="#004A82" rx="8"/>
  <text x="640" y="320" text-anchor="middle" fill="#FFFFFF" font-family="Microsoft YaHei, Arial, sans-serif" font-size="28">t1_kick_demo.mp4</text>
""" + footer(32)))
add("33_video_t1_trial", image_page(33, "T1 stable trial-0001", "06_t1_metrics.png"))
add("34_video_field", image_page(34, "Field 穿门 30/30", "14_field_role_analysis.png"))
add("35_video_chip", image_page(35, "Chip 挑射 3/3", "07_chip_metrics.png"))
add("36_video_archive", bullet_page(36, "完整视频归档（83 段）", [
    "Mock → MuJoCo → 调参 → trial×30 → field×30 → chip×3",
    "目录：E:/tt1/outputs/videos/",
    "完整版：docs/Booster_T1_答辩_PPT_美化.pptx（148 页 · ~48 MB）",
]))
add("37_chapter_experiments", chapter("06", "实验数据与图表", "T1 · Field · Chip · RL"))
add("38_success_rates", image_page(38, "四环境成功率", "05_experiment_success_rates.png", "图5"))
add("39_t1_metrics", image_page(39, "T1 stable 30 trials", "06_t1_metrics.png", "图6"))
add("40_field_analysis", image_page(40, "Field 12 档站位", "14_field_role_analysis.png", "图14"))
add("41_env_compare", image_page(41, "跨环境指标对比", "18_env_metrics_compare.png", "图18"))
add("42_failure_rl", wrap(header("失误统计 · RL 训练曲线", 42) + """
  <image x="60" y="110" width="560" height="400" xlink:href="../images/16_failure_breakdown.png" preserveAspectRatio="xMidYMid meet"/>
  <image x="660" y="110" width="560" height="400" xlink:href="../images/09_rl_training_curve.png" preserveAspectRatio="xMidYMid meet"/>
""" + footer(42)))
add("43_challenge_status", bullet_page(43, "挑战功能完成度", [
    "平踢高进球 → ✅ T1 + Field 100%",
    "高踢/挑射 → ✅ 3/3 chip",
    "踢后平衡 → ✅ 0/30 跌倒",
    "强化学习 → ⚠️ 未超基线",
    "模仿学习/ROS2 → ❌ 接口预留",
]))
add("44_chapter_engineering", chapter("07", "软件工程交付", "docs · pytest · 验收"))
add("45_docs_tests", bullet_page(45, "docs 与测试体系", [
    "docs/ 18 份：SRS → 验收报告",
    "pytest 144 collected",
    "run_acceptance.sh → 109 passed",
    "完整追踪矩阵 FR→设计→测试→验收",
]))
add("46_commands_viewer", bullet_page(46, "命令速查 · Live Viewer", [
    "pytest tests/unit tests/integration -v",
    "python scripts/run_t1_stable_batch.py --trials 30",
    "Studio 打开 XML 不会主动踢球",
    "正确入口：run_live_viewer / run_viewer_kick.py",
]))
add("47_chapter_summary", chapter("08", "总结与展望", "可验收 · 可复现 · 可扩展"))
add("48_three_pillars", bullet_page(48, "成果三板斧", [
    "可验收：P0 通过 · AT 对照完整",
    "可复现：seed 固定 · JSON/CSV/MP4 链完整",
    "可扩展：四类接口 · Mock/MuJoCo/RL 可替换",
]))
add("49_qa_summary", bullet_page(49, "创新 · 局限 · Q&amp;A", [
    "创新：E:/T1→tt1 叙事 · cross_z · quintic 收腿",
    "局限：演示级 kinematic · RL 未上 T1",
    "Q: 为何不用 RL？ A: E:/T1 12 版未超 73%",
    "Q: Mock 可信吗？ A: MuJoCo 100% 交叉验证",
], "感谢聆听！"))
add("50_ending", wrap(f"""  <rect width="1280" height="720" fill="#FFFFFF"/>
  <rect x="0" y="0" width="1280" height="6" fill="#006BB7"/>
  <image x="390" y="140" width="500" height="150" xlink:href="{LOGO_B}" preserveAspectRatio="xMidYMid meet"/>
  <text x="640" y="400" text-anchor="middle" fill="#1A2E44" font-family="Microsoft YaHei, Arial, sans-serif" font-size="48" font-weight="bold">感谢聆听</text>
  <text x="640" y="450" text-anchor="middle" fill="#006BB7" font-family="Microsoft YaHei, Arial, sans-serif" font-size="18">Booster T1 · E:/tt1 · 2026-07-14</text>
  <rect x="0" y="560" width="1280" height="160" fill="#006BB7"/>
  <text x="640" y="630" text-anchor="middle" fill="#FFFFFF" font-family="Microsoft YaHei, Arial, sans-serif" font-size="16">完整视频版：docs/Booster_T1_答辩_PPT_美化.pptx</text>
  <text x="1220" y="695" text-anchor="middle" fill="#FFFFFF" fill-opacity="0.5" font-family="Arial, sans-serif" font-size="11">50</text>
</svg>"""))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, content in PAGES:
        path = OUT / f"{name}.svg"
        path.write_text(content, encoding="utf-8")
        print(f"wrote {path.name}")
    print(f"total: {len(PAGES)} pages")


if __name__ == "__main__":
    main()

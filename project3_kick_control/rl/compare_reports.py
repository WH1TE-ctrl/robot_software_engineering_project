"""Compare baseline and residual RL evaluation reports."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compare RL evaluation reports.")
    parser.add_argument("--baseline", default="outputs/rl/evaluation_report_baseline.json")
    parser.add_argument("--residual", default="outputs/rl/evaluation_report_residual.json")
    parser.add_argument("--config", default=None, help="Optional config path for report header.")
    parser.add_argument(
        "--training-rewards",
        default=None,
        help="Optional training_rewards.json path (auto-detected from report dir if omitted).",
    )
    parser.add_argument("--output", default="docs/rl_comparison_report.md")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    baseline = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    residual = json.loads(Path(args.residual).read_text(encoding="utf-8"))
    markdown = render_comparison(
        baseline,
        residual,
        config_path=args.config,
        training_rewards_path=_resolve_training_rewards(args.baseline, args.training_rewards),
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(markdown, encoding="utf-8")
    print(f"[compare_rl] Wrote {output}")
    return 0


def _resolve_training_rewards(baseline_path: str, explicit: str | None) -> Path | None:
    if explicit:
        path = Path(explicit)
        return path if path.is_file() else None
    candidate = Path(baseline_path).parent / "training_rewards.json"
    return candidate if candidate.is_file() else None


def render_comparison(
    baseline: dict,
    residual: dict,
    *,
    config_path: str | None = None,
    training_rewards_path: Path | None = None,
) -> str:
    base = baseline["summary"]
    res = residual["summary"]
    config_label = config_path or baseline.get("config") or residual.get("config") or "residual_kick.yaml"
    rows = [
        ("episodes", base["episodes"], res["episodes"], "count"),
        ("overall_success_rate", base["overall_success_rate"], res["overall_success_rate"], "rate"),
        ("contact_success_rate", base["contact_success_rate"], res["contact_success_rate"], "rate"),
        ("direction_success_rate", base["direction_success_rate"], res["direction_success_rate"], "rate"),
        ("goal_success_rate", base["goal_success_rate"], res["goal_success_rate"], "rate"),
        ("stability_success_rate", base["stability_success_rate"], res["stability_success_rate"], "rate"),
        ("robot_fell_rate", base["robot_fell_rate"], res["robot_fell_rate"], "rate"),
        ("mean_total_reward", base["mean_total_reward"], res["mean_total_reward"], "value"),
        ("mean_ball_distance", base["mean_ball_distance"], res["mean_ball_distance"], "value"),
        ("mean_maximum_ball_speed", base["mean_maximum_ball_speed"], res["mean_maximum_ball_speed"], "value"),
        ("mean_direction_error_deg", base["mean_direction_error_deg"], res["mean_direction_error_deg"], "value"),
        ("mean_recovery_time", base.get("mean_recovery_time"), res.get("mean_recovery_time"), "value"),
        ("mean_final_ball_x", base["mean_final_ball_x"], res["mean_final_ball_x"], "value"),
    ]

    lines = [
        "# 残差 PPO vs 规则基线对比报告",
        "",
        "阶段：16 - 挑战功能（Mock 环境）",
        "",
        f"**配置**：`{config_label}`",
        "",
        "## 策略说明",
        "",
        f"- **规则基线**：`{baseline['policy']}`（零残差，纯 FSM + 关键帧）",
        f"- **残差 PPO**：`{residual['policy']}`",
        "",
        "## 汇总对比",
        "",
        "| 指标 | 规则基线 | 残差 PPO | 差值 (残差-基线) | 更好方向 |",
        "|---|---:|---:|---:|---|",
    ]

    for name, bval, rval, kind in rows:
        if bval is None and rval is None:
            continue
        btxt = _fmt(bval, kind)
        rtxt = _fmt(rval, kind)
        if bval is None or rval is None:
            delta = "N/A"
            better = "-"
        else:
            delta_val = float(rval) - float(bval)
            delta = _fmt(delta_val, kind)
            if kind == "rate" or name in {
                "mean_total_reward",
                "mean_ball_distance",
                "mean_maximum_ball_speed",
                "mean_final_ball_x",
            }:
                better = "残差 ↑" if delta_val > 0 else ("基线 ↑" if delta_val < 0 else "持平")
            elif name == "mean_direction_error_deg" or name == "robot_fell_rate":
                better = "残差 ↓" if delta_val < 0 else ("基线 ↓" if delta_val > 0 else "持平")
            else:
                better = "残差 ↑" if delta_val > 0 else ("基线 ↑" if delta_val < 0 else "持平")
        lines.append(f"| {name} | {btxt} | {rtxt} | {delta} | {better} |")

    if training_rewards_path is not None:
        lines.extend(["", "## 训练曲线观察", ""])
        lines.extend(_training_section(training_rewards_path, base["mean_total_reward"]))

    verdict = _verdict(base, res)
    lines.extend(["", "## 结论", "", verdict, ""])
    if _residual_loses(base, res):
        lines.extend([
            "",
            "## 建议下一步（仍限 Mock）",
            "",
            "- 增大 `rl.max_residual` 或调整奖励权重，使残差对触球方向/速度更敏感。",
            "- 尝试 curriculum：先在 `success_probability=0.9` 训练，再降至 0.75。",
            "- 检查 `goal_success`：当前球门 x=3.0，可微调 `kick.strength` 或 CONTACT 关键帧。",
            "- **暂不建议接入 T1 MuJoCo 残差**，除非 Mock 困难配置下残差显著优于基线。",
            "",
        ])
    return "\n".join(lines)


def _training_section(path: Path, baseline_reward: float) -> list[str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rewards = payload.get("episode_rewards", [])
    if not rewards:
        return ["- 未找到训练回报记录。"]

    first = float(rewards[0])
    last = float(rewards[-1])
    mean = sum(float(v) for v in rewards) / len(rewards)
    minimum = min(float(v) for v in rewards)
    maximum = max(float(v) for v in rewards)
    rel = path.parent / "training_reward_curve.png"
    lines = [
        f"- 训练 rollout 数：**{len(rewards)}**（见 `{path}`）",
        f"- 回报范围：**{minimum:.2f} ~ {maximum:.2f}**，均值 **{mean:.2f}**",
        f"- 首/末 rollout：**{first:.2f} → {last:.2f}**；规则基线评估均值 **{baseline_reward:.2f}**",
    ]
    if rel.is_file():
        lines.append(f"- 曲线图：`{rel.as_posix()}`")
    if abs(last - first) < 1.0 and abs(mean - baseline_reward) < 2.0:
        lines.append("- 训练回报与基线接近且波动有限，策略可能仍接近零残差或未学到稳定改进。")
    elif last > first + 2.0:
        lines.append("- 训练末期回报高于初期，存在学习信号，但评估集上未必泛化。")
    return lines


def _residual_loses(base: dict, res: dict) -> bool:
    checks = [
        ("goal_success_rate", 1),
        ("mean_total_reward", 1),
        ("mean_ball_distance", 1),
        ("mean_direction_error_deg", -1),
    ]
    wins = 0
    losses = 0
    for key, direction in checks:
        delta = (float(res.get(key) or 0.0) - float(base.get(key) or 0.0)) * direction
        if abs(delta) < 0.01:
            continue
        if delta > 0:
            wins += 1
        elif delta < 0:
            losses += 1
    return losses >= wins


def _verdict(base: dict, res: dict) -> str:
    checks = [
        ("overall_success_rate", 1, 0.01),
        ("goal_success_rate", 1, 0.01),
        ("mean_total_reward", 1, 0.5),
        ("mean_ball_distance", 1, 0.05),
        ("mean_maximum_ball_speed", 1, 0.05),
        ("mean_direction_error_deg", -1, 0.1),
        ("robot_fell_rate", -1, 0.01),
    ]
    meaningful = []
    for key, direction, threshold in checks:
        bval = float(base.get(key) or 0.0)
        rval = float(res.get(key) or 0.0)
        delta = (rval - bval) * direction
        if abs(delta) >= threshold:
            meaningful.append((key, delta))

    if not meaningful:
        return (
            "残差 PPO 与规则基线 **实质持平**（差异低于判定阈值）。"
            "在当前 Mock 设定下，规则基线已接近性能上限或 PPO 策略退化为近零残差，"
            "未观察到可量化的残差优势。"
            "**暂不建议接入 T1 MuJoCo**；可继续提高 Mock 难度或调整奖励/残差幅度后重训。"
        )

    wins = sum(1 for _, delta in meaningful if delta > 0)
    losses = sum(1 for _, delta in meaningful if delta < 0)
    if wins > losses:
        return "残差 PPO 在若干关键指标上取得 **可量化提升**，可考虑更高步数训练后接入 T1 MuJoCo。"
    if losses > wins:
        return (
            "残差 PPO **尚未稳定超越** 规则基线，部分指标（如 goal_success、回报或方向误差）"
            "反而劣于零残差基线。Mock 随机性已引入，但 PPO 未学到可泛化的补偿策略。"
            "**暂不建议接入 T1 MuJoCo**。"
        )
    return (
        "残差 PPO **尚未稳定超越** 规则基线。建议增加 `rl.total_timesteps`、"
        "启用 `rl.ball_position_noise_xy` 与 Mock 随机项，并检查 `rl.max_residual`。"
    )


def _fmt(value, kind: str) -> str:
    if value is None:
        return "N/A"
    if kind == "rate":
        return f"{100.0 * float(value):.1f}%"
    if kind == "count":
        return str(int(value))
    return f"{float(value):.4f}"


if __name__ == "__main__":
    raise SystemExit(main())
